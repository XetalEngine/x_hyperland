/* A stable, per-display app strip for Minimize's Inside Waybar presentation.
 * Hyprland snapshots are read off the GTK thread. Buttons are keyed by window
 * address and PID, so minimize, restore and title changes never recreate them. */
#include "../../language/gtk_translation.h"
#include "../pins/waybar_cffi_module.h"
#include <gtk-layer-shell.h>
#include <gio/gunixsocketaddress.h>
#include <gio/gdesktopappinfo.h>
#include <json-glib/json-glib.h>
#include <glib/gstdio.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include "previews.h"
#include "minimize.h"
#include "../options/menu.h"
#include "../options/popup.h"
#include "../app_icon.h"
#include "../button_strip_motion.h"
#include "window_drag.h"

const size_t wbcffi_version = 2;

typedef struct {
    GtkWidget *root, *box, *menu;
    GHashTable *windows, *icons, *catalog, *order;
    GFileMonitor *app_monitor;
    GAppInfoMonitor *apps;
    gulong apps_handler;
    GCancellable *cancel;
    BarMinimize settings;
    char *socket, *activate, *active, *target_dir, *target_path, *target_contents, *app_helper;
    char *order_path, *order_contents;
    GdkDragContext *drag_context;
    GtkWidget *drop_button, *drag_button;
    GPtrArray *drag_original;
    gboolean drop_after, drag_committed;
    int order_monitor, drag_x;
    guint drag_scroll_timer;
    StripMotion motion;
    gint64 published, last_snapshot;
    int monitor;
    GdkRGBA style_accent;
    GtkCssProvider *workspace_css;
    guint timer, refs;
    gboolean alive, loading, ready, styled, catalog_loading, catalog_pending;
} Taskbar;

typedef struct {
    Taskbar *owner;
    GtkWidget *button, *box, *image, *label, *tile;
    char *address, *stable_id, *app_class, *initial_class, *workspace;
    gint64 pid;
    gboolean seen, minimized, dragged;
    double press_x, press_y;
} TaskWindow;

typedef struct { char *clients, *monitors, *active; } Snapshot;
static void publish_targets(Taskbar *bar);
static void load_catalog(Taskbar *bar);

static const char *string_member(JsonObject *object, const char *key) {
    JsonNode *node = json_object_get_member(object, key);
    return node && json_node_get_value_type(node) == G_TYPE_STRING ? json_node_get_string(node) : "";
}
static gint64 int_member(JsonObject *object, const char *key, gint64 fallback) {
    JsonNode *node = json_object_get_member(object, key);
    return node && json_node_get_value_type(node) == G_TYPE_INT64 ? json_node_get_int(node) : fallback;
}
static gboolean bool_member(JsonObject *object, const char *key) {
    JsonNode *node = json_object_get_member(object, key);
    return node && json_node_get_value_type(node) == G_TYPE_BOOLEAN && json_node_get_boolean(node);
}
static gboolean valid_address(const char *address) {
    if (!g_str_has_prefix(address, "0x") || !address[2] || strlen(address) > 18) return FALSE;
    for (const char *p = address+2; *p; ++p) if (!g_ascii_isxdigit(*p)) return FALSE;
    return g_ascii_strtoull(address, NULL, 16) != 0;
}

static void offer_workspace_move(TaskWindow *window, GtkWidget *source) {
    if (!window->workspace || window->pid <= 0 || window->minimized) return;
    GVariant *identity = g_variant_new("(sxss)", window->address, window->pid,
                                      window->workspace, window->owner->activate);
    g_object_set_data_full(G_OBJECT(source), FUSION_WINDOW_DRAG, g_variant_ref_sink(identity),
                           (GDestroyNotify)g_variant_unref);
}

static void motion_settled(gpointer data) { publish_targets(data); }
#include "taskbar_order.h"

static void release(Taskbar *bar) {
    if (--bar->refs) return;
    g_object_unref(bar->cancel); g_free(bar->socket); g_free(bar->activate); g_free(bar->active);
    g_hash_table_unref(bar->order);g_free(bar->order_path);g_free(bar->order_contents);
    g_free(bar->target_dir);g_free(bar->target_path);g_free(bar->target_contents);g_free(bar->app_helper);g_free(bar);
}
static void snapshot_free(gpointer data) {
    Snapshot *snapshot = data;
    g_free(snapshot->clients); g_free(snapshot->monitors); g_free(snapshot->active); g_free(snapshot);
}

/* The socket has a one-second deadline and bounded replies. Cancellation also
 * interrupts reads when Waybar destroys the module or the output disappears. */
static char *query(const char *path, const char *command, GCancellable *cancel, GError **error) {
    GSocketClient *client = g_socket_client_new(); g_socket_client_set_timeout(client, 1);
    GSocketAddress *address = g_unix_socket_address_new(path);
    GSocketConnection *connection = g_socket_client_connect(client, G_SOCKET_CONNECTABLE(address), cancel, error);
    g_object_unref(address); g_object_unref(client);
    if (!connection) return NULL;
    GString *reply = g_string_new(NULL);
    gboolean ok = g_output_stream_write_all(g_io_stream_get_output_stream(G_IO_STREAM(connection)),
                                             command, strlen(command), NULL, cancel, error);
    while (ok) {
        char buffer[8192];
        gssize count = g_input_stream_read(g_io_stream_get_input_stream(G_IO_STREAM(connection)), buffer, sizeof buffer, cancel, error);
        if (count <= 0) { ok = count == 0; break; }
        if (reply->len + count > 8*1024*1024) {
            g_set_error_literal(error, G_IO_ERROR, G_IO_ERROR_FAILED, "Hyprland reply is too large"); ok = FALSE; break;
        }
        g_string_append_len(reply, buffer, count);
    }
    g_object_unref(connection);
    return g_string_free(reply, !ok);
}
static void read_snapshot(GTask *task, gpointer source, gpointer data, GCancellable *cancel) {
    Taskbar *bar = data; Snapshot *snapshot = g_new0(Snapshot, 1); GError *error = NULL;
    snapshot->monitors = query(bar->socket, "j/monitors", cancel, &error);
    if (snapshot->monitors) snapshot->clients = query(bar->socket, "j/clients", cancel, &error);
    if (snapshot->clients) snapshot->active = query(bar->socket, "j/activewindow", cancel, &error);
    if (error) { snapshot_free(snapshot); g_task_return_error(task, error); }
    else g_task_return_pointer(task, snapshot, snapshot_free);
}

static void index_icon(Taskbar *bar, const char *name, GIcon *icon) {
    if (!name || !*name || !icon) return;
    char *key = g_utf8_casefold(name, -1);
    if (g_str_has_suffix(key, ".desktop")) key[strlen(key)-8] = '\0';
    if (g_hash_table_contains(bar->icons, key)) g_free(key);
    else g_hash_table_insert(bar->icons, key, g_object_ref(icon));
}
static void load_icons(Taskbar *bar) {
    g_hash_table_remove_all(bar->icons);
    GList *apps = g_app_info_get_all();
    for (GList *it = apps; it; it = it->next) {
        GAppInfo *app = it->data; GIcon *icon = g_app_info_get_icon(app);
        index_icon(bar, g_app_info_get_id(app), icon);
        if (G_IS_DESKTOP_APP_INFO(app)) index_icon(bar, g_desktop_app_info_get_startup_wm_class(G_DESKTOP_APP_INFO(app)), icon);
    }
    g_list_free_full(apps, g_object_unref);
}
static gpointer window_entry(TaskWindow *window, GHashTable *entries) {
    const char *names[] = {window->app_class, window->initial_class};
    for (guint i = 0; i < G_N_ELEMENTS(names); ++i) {
        if (!names[i] || !*names[i]) continue;
        g_autofree char *key = g_utf8_casefold(names[i], -1);
        gpointer entry = g_hash_table_lookup(entries, key);
        /* Some Electron windows use the app's spaced name as their class
         * while the corresponding desktop ID uses hyphens (GitHub Desktop). */
        if (!entry && strchr(key, ' ')) entry = g_hash_table_lookup(entries, g_strdelimit(key, " ", '-'));
        if (entry) return entry;
    }
    return NULL;
}
static JsonObject *window_app(TaskWindow *window) {
    return window_entry(window, window->owner->catalog);
}
static GIcon *window_icon(TaskWindow *window) {
    JsonObject *app = window_app(window);
    const char *override = app ? string_member(app, "icon") : "";
    if (*override) return fusion_app_icon(override);
    GIcon *icon = window_entry(window, window->owner->icons);
    if (icon) return g_object_ref(icon);
    GtkIconTheme *theme = gtk_icon_theme_get_for_screen(gtk_widget_get_screen(window->image));
    const char *fallback = !strcmp(window->app_class, "xetal-files") ? "system-file-manager" :
        !strcmp(window->app_class, "hypr-control") ? "preferences-system" :
        !strcmp(window->app_class, "xetal-control-panel") ? "preferences-desktop" : "application-x-executable";
    const char *name = gtk_icon_theme_has_icon(theme, window->app_class) ? window->app_class : fallback;
    return g_themed_icon_new(name);
}
static void set_icon(TaskWindow *window) {
    GIcon *icon = window_icon(window);
    fusion_app_image(window->image, icon);
    if (window->tile) fusion_app_image(gtk_bin_get_child(GTK_BIN(window->tile)), icon);
    g_object_unref(icon);
}
static void apps_changed(GAppInfoMonitor *monitor, gpointer data) {
    Taskbar *bar = data; load_icons(bar);
    GHashTableIter iter; gpointer value; g_hash_table_iter_init(&iter, bar->windows);
    while (g_hash_table_iter_next(&iter, NULL, &value)) set_icon(value);
    load_catalog(bar);
}

static void catalog_completed(GObject *source, GAsyncResult *result, gpointer data) {
    Taskbar *bar = data; char *out=NULL, *err=NULL; GError *error=NULL;
    gboolean ok = g_subprocess_communicate_utf8_finish(G_SUBPROCESS(source), result, &out, &err, &error)
                  && g_subprocess_get_successful(G_SUBPROCESS(source));
    bar->catalog_loading = FALSE;
    if (bar->alive && ok && out && strlen(out)<4*1024*1024) {
        JsonParser *parser=json_parser_new();
        if (json_parser_load_from_data(parser,out,-1,NULL) && JSON_NODE_HOLDS_OBJECT(json_parser_get_root(parser))) {
            JsonObject *root=json_node_get_object(json_parser_get_root(parser));
            GList *keys=json_object_get_members(root);
            g_hash_table_remove_all(bar->catalog);
            for(GList *it=keys;it;it=it->next) {
                JsonNode *node=json_object_get_member(root,it->data);
                if(JSON_NODE_HOLDS_OBJECT(node))
                    g_hash_table_insert(bar->catalog,g_strdup(it->data),json_object_ref(json_node_get_object(node)));
            }
            g_list_free(keys);
            GHashTableIter iter;gpointer value;g_hash_table_iter_init(&iter,bar->windows);
            while(g_hash_table_iter_next(&iter,NULL,&value)) set_icon(value);
        }
        g_object_unref(parser);
    }
    if(bar->alive && bar->catalog_pending) load_catalog(bar);
    g_clear_error(&error);g_free(out);g_free(err);g_object_unref(source);release(bar);
}
static void load_catalog(Taskbar *bar) {
    if(!bar->alive) return;
    if(bar->catalog_loading) {bar->catalog_pending=TRUE;return;}
    bar->catalog_pending=FALSE;
    const char *argv[]={"python3",bar->app_helper,"catalog",NULL};
    GSubprocess *child=g_subprocess_newv(argv,G_SUBPROCESS_FLAGS_STDOUT_PIPE|G_SUBPROCESS_FLAGS_STDERR_PIPE,NULL);
    if(!child) return;
    bar->catalog_loading=TRUE;++bar->refs;
    g_subprocess_communicate_utf8_async(child,NULL,bar->cancel,catalog_completed,bar);
}
static void catalog_changed(GFileMonitor *monitor,GFile *file,GFile *other,GFileMonitorEvent event,gpointer data) {
    char *name=g_file_get_basename(file), *next=other?g_file_get_basename(other):NULL;
    const char *files[]={"bar-pins.json","shortcuts.json","bar-apps.json"};
    for(guint i=0;i<G_N_ELEMENTS(files);++i) if(!g_strcmp0(name,files[i])||!g_strcmp0(next,files[i])) {load_catalog(data);break;}
    g_free(name);g_free(next);
}
static void app_action(GtkMenuItem *item,gpointer data) {
    Taskbar *bar=data;
    const char *argv[]={"python3",bar->app_helper,g_object_get_data(G_OBJECT(item),"action"),
                       g_object_get_data(G_OBJECT(item),"app-id"),NULL};
    GSubprocess *child=g_subprocess_newv(argv,G_SUBPROCESS_FLAGS_NONE,NULL);
    if(child) g_object_unref(child);
}
static void add_app_action(GtkWidget *menu,Taskbar *bar,const char *title,const char *action,const char *id) {
    GtkWidget *item=gtk_menu_item_new_with_label(title);
    g_object_set_data_full(G_OBJECT(item),"action",g_strdup(action),g_free);
    g_object_set_data_full(G_OBJECT(item),"app-id",g_strdup(id),g_free);
    g_signal_connect(item,"activate",G_CALLBACK(app_action),bar);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu),item);
}
static GtkWidget *app_menu(TaskWindow *window) {
    Taskbar *bar=window->owner;GtkWidget *menu=gtk_menu_new();
    xetal_popup_track(menu,&bar->menu,NULL,NULL);
    JsonObject *app=window_app(window);
    if(app) {
        const char *id=string_member(app,"id");gboolean pinned=bool_member(app,"pinned");
        add_app_action(menu,bar,pinned?"Unpin from Waybar":"Pin to Waybar",pinned?"unpin":"pin",id);
        add_app_action(menu,bar,"Change icon…","icon",id);
    } else {
        add_app_action(menu,bar,"Pin to Waybar…","pin-class",window->app_class);
        GtkWidget *item=gtk_menu_item_new_with_label(fusion_gtk_text("Change icon…"));gtk_widget_set_sensitive(item,FALSE);
        gtk_widget_set_tooltip_text(item,fusion_gtk_text("Choose a launcher with Pin to Waybar first."));
        gtk_menu_shell_append(GTK_MENU_SHELL(menu),item);
    }
    xetal_append_window_close(menu, window->button);
    return menu;
}
static gboolean app_press(GtkWidget *widget,GdkEventButton *event,gpointer data) {
    if(event->button==1) {
        TaskWindow *window=data;window->dragged=FALSE;
        window->press_x=event->x;window->press_y=event->y;
    }
    if(event->button!=3) return FALSE;
    GtkWidget *menu=app_menu(data);gtk_widget_show_all(menu);
    gtk_menu_popup_at_pointer(GTK_MENU(menu),(GdkEvent *)event);return TRUE;
}
static gboolean app_keyboard_menu(GtkWidget *widget,gpointer data) {
    GtkWidget *menu=app_menu(data);gtk_widget_show_all(menu);
    gtk_menu_popup_at_widget(GTK_MENU(menu),widget,GDK_GRAVITY_SOUTH_WEST,GDK_GRAVITY_NORTH_WEST,NULL);
    return TRUE;
}

static void activate(GtkButton *button, gpointer data) {
    TaskWindow *window = data;
    if (window->dragged || !window->owner->alive) return;
    publish_targets(window->owner);
    const char *argv[] = {"python3", window->owner->activate, window->address, NULL};
    GError *error = NULL;
    GSubprocess *child = g_subprocess_newv(argv, G_SUBPROCESS_FLAGS_STDOUT_SILENCE | G_SUBPROCESS_FLAGS_STDERR_SILENCE, &error);
    if (child) g_object_unref(child);
    if (error) { g_warning("Fusion app strip: %s", error->message); g_error_free(error); }
}
#include "workspace_apps.h"

static void free_window(gpointer data) {
    TaskWindow *window = data;
    if (window->tile) gtk_widget_destroy(window->tile);
    if(window->owner->drop_button==window->button)task_drop_clear(window->owner);
    g_signal_handlers_disconnect_by_data(window->button,window);
    gtk_widget_destroy(window->button);
    g_free(window->workspace); g_free(window->stable_id);
    g_free(window->address); g_free(window->app_class); g_free(window->initial_class); g_free(window);
}
static TaskWindow *add_window(Taskbar *bar, const char *address, gint64 pid, const char *stable_id) {
    TaskWindow *window = g_new0(TaskWindow, 1);
    window->owner = bar; window->address = g_strdup(address); window->pid = pid;
    window->stable_id = g_strdup(stable_id);
    window->button = gtk_button_new(); window->box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    xetal_set_window_close_target(window->button, bar->activate, address, pid, stable_id);
    window->image = gtk_image_new(); window->label = gtk_label_new("");
    gtk_image_set_pixel_size(GTK_IMAGE(window->image), FUSION_APP_ICON_SIZE);
    /* Reserve the same space with and without a Fireball: restoring does not
     * shift any neighbouring icons or change their pointer targets. */
    gtk_widget_set_size_request(window->image, 34, 28);
    gtk_label_set_ellipsize(GTK_LABEL(window->label), PANGO_ELLIPSIZE_END);
    gtk_label_set_max_width_chars(GTK_LABEL(window->label), 18);
    gtk_widget_set_margin_end(window->label, 6);
    gtk_widget_set_no_show_all(window->label, TRUE);
    gtk_container_add(GTK_CONTAINER(window->button), window->box);
    gtk_box_pack_start(GTK_BOX(window->box), window->image, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(window->box), window->label, FALSE, FALSE, 0);
    GtkStyleContext *style = gtk_widget_get_style_context(window->button);
    gtk_style_context_add_class(style, "taskbar-window"); gtk_style_context_add_class(style, "running-task");
    g_object_set_data_full(G_OBJECT(window->button), "fusion-preview-address", g_strdup(address), g_free);
    g_object_set_data(G_OBJECT(window->button), "fusion-task-window", window);
    g_signal_connect(window->button, "clicked", G_CALLBACK(activate), window);
    g_signal_connect(window->button, "button-press-event", G_CALLBACK(app_press), window);
    g_signal_connect(window->button, "popup-menu", G_CALLBACK(app_keyboard_menu), window);
    task_drag_attach(window);
    gtk_box_pack_start(GTK_BOX(bar->box), window->button, FALSE, FALSE, 0);
    gtk_widget_show_all(window->button);
    g_hash_table_insert(bar->windows, window->address, window); return window;
}
static void present(TaskWindow *window) {
    BarMinimize fire = window->owner->settings;
    fire.enabled = fire.enabled && window->minimized; fire.text = FALSE;
    bar_minimize_task(window->button, &fire);
    gtk_widget_set_visible(window->label, window->owner->settings.text);
}

/* Match logical output origins, not the focused display. This also works on
 * scaled/rotated outputs and when the bar is on the unfocused monitor. */
static int monitor_id(JsonArray *monitors, int x, int y) {
    for (guint i = 0; i < json_array_get_length(monitors); ++i) {
        JsonNode *node = json_array_get_element(monitors, i);
        if (!JSON_NODE_HOLDS_OBJECT(node)) continue;
        JsonObject *monitor = json_node_get_object(node);
        if (int_member(monitor, "x", G_MININT) == x && int_member(monitor, "y", G_MININT) == y)
            return int_member(monitor, "id", -1);
    }
    return -1;
}
static gboolean minimized_client(JsonObject *client) {
    JsonNode *node = json_object_get_member(client, "workspace");
    return node && JSON_NODE_HOLDS_OBJECT(node) &&
        g_str_has_prefix(string_member(json_node_get_object(node), "name"), "special:xetal-minimized-ws-");
}
static void reconcile(Taskbar *bar, JsonArray *clients, int monitor) {
    /* Keep the drag source alive until GTK releases its grab. The next complete
     * snapshot reconciles any windows that closed or changed monitors meanwhile. */
    if (bar->drag_context) return;
    if (bar->settings.enabled) task_order_load(bar, monitor);
    GHashTable *rows = workspace_rows(bar);
    GHashTableIter iter; gpointer value; g_hash_table_iter_init(&iter, bar->windows);
    while (g_hash_table_iter_next(&iter, NULL, &value)) ((TaskWindow *)value)->seen = FALSE;
    for (guint i = 0; i < json_array_get_length(clients); ++i) {
        JsonNode *node = json_array_get_element(clients, i);
        if (!JSON_NODE_HOLDS_OBJECT(node)) continue;
        JsonObject *client = json_node_get_object(node);
        const char *address = string_member(client, "address"), *app_class = string_member(client, "class");
        gboolean minimized = minimized_client(client);
        TaskWindow *window = g_hash_table_lookup(bar->windows, address);
        if (!valid_address(address) || !bool_member(client, "mapped") || int_member(client, "monitor", -1) != monitor ||
            (bool_member(client, "hidden") && !minimized && !window) || g_str_has_prefix(app_class, "xetal-startup-")) continue;
        gint64 pid = int_member(client, "pid", -1);
        const char *stable_id = string_member(client, "stableId");
        if (window && (window->pid != pid || strcmp(window->stable_id, stable_id))) {
            g_hash_table_remove(bar->windows, address);
            window = NULL;
        }
        if (!window) window = add_window(bar, address, pid, stable_id);
        window->seen = TRUE; window->minimized = minimized;
        const char *initial = string_member(client, "initialClass");
        if (g_strcmp0(window->app_class, app_class) || g_strcmp0(window->initial_class, initial)) {
            g_free(window->app_class); g_free(window->initial_class);
            window->app_class = g_strdup(app_class); window->initial_class = g_strdup(initial); set_icon(window);
        }
        const char *title = string_member(client, "title"); if (!*title) title = *app_class ? app_class : "Application";
        if (strcmp(gtk_label_get_text(GTK_LABEL(window->label)), title)) {
            gtk_label_set_text(GTK_LABEL(window->label), title);
            gtk_widget_set_tooltip_text(window->box, title);
            atk_object_set_name(gtk_widget_get_accessible(window->button), title);
        }
        GtkStyleContext *style = gtk_widget_get_style_context(window->button);
        if (!minimized && !g_strcmp0(address, bar->active)) gtk_style_context_add_class(style, "active");
        else gtk_style_context_remove_class(style, "active");
        if (minimized) gtk_style_context_add_class(style, "minimized"); else gtk_style_context_remove_class(style, "minimized");
        atk_object_set_description(gtk_widget_get_accessible(window->button), minimized ? "Minimized · Click to restore · Drag to reorder" : "Open · Click to switch to this window · Drag to reorder");
        JsonNode *workspace = json_object_get_member(client, "workspace");
        long id = workspace && JSON_NODE_HOLDS_OBJECT(workspace) ? int_member(json_node_get_object(workspace), "id", 0) : 0;
        fusion_preview_attach(window->button, id); present(window);
        workspace_app_update(window, workspace && JSON_NODE_HOLDS_OBJECT(workspace) ?
                             json_node_get_object(workspace) : NULL, rows, title);
    }
    g_hash_table_iter_init(&iter, bar->windows);
    while (g_hash_table_iter_next(&iter, NULL, &value)) if (!((TaskWindow *)value)->seen) g_hash_table_iter_remove(&iter);
    g_hash_table_unref(rows);
    if (bar->settings.enabled) { task_order_restore(bar); task_order_save(bar); }
}
static void update_visibility(Taskbar *bar) {
    gboolean ready = bar->ready && bar->settings.enabled;
    g_object_set_data(G_OBJECT(bar->root), "xetal-tasks-ready", GINT_TO_POINTER(ready));
    gtk_widget_set_visible(bar->root, ready && g_hash_table_size(bar->windows) > 0);
}
static void clear_targets(Taskbar *bar) {
    char *current=NULL;
    if (bar->target_path && g_file_get_contents(bar->target_path,&current,NULL,NULL) &&
        !g_strcmp0(current,bar->target_contents)) g_unlink(bar->target_path);
    g_free(current);g_clear_pointer(&bar->target_path,g_free);g_clear_pointer(&bar->target_contents,g_free);
}
/* Logical icon bounds on the output, including margins, scaling and scrolling.
 * Native minimize reads this small atomic snapshot only when a flight starts. */
static void publish_targets(Taskbar *bar) {
    if (!bar->target_dir || bar->monitor<0) return;
    if (!bar->alive || !bar->settings.enabled || !gtk_widget_get_mapped(bar->root)) { clear_targets(bar);return; }
    GtkWidget *top=gtk_widget_get_toplevel(bar->root);
    if (!GTK_IS_WINDOW(top) || !gtk_layer_is_layer_window(GTK_WINDOW(top))) return;
    GdkMonitor *monitor=gtk_layer_get_monitor(GTK_WINDOW(top));if (!monitor) return;
    GdkRectangle area;gdk_monitor_get_geometry(monitor,&area);
    int left=gtk_layer_get_margin(GTK_WINDOW(top),GTK_LAYER_SHELL_EDGE_LEFT),right=gtk_layer_get_margin(GTK_WINDOW(top),GTK_LAYER_SHELL_EDGE_RIGHT);
    int upper=gtk_layer_get_margin(GTK_WINDOW(top),GTK_LAYER_SHELL_EDGE_TOP),lower=gtk_layer_get_margin(GTK_WINDOW(top),GTK_LAYER_SHELL_EDGE_BOTTOM);
    int width=gtk_widget_get_allocated_width(top),height=gtk_widget_get_allocated_height(top);
    int origin_x=gtk_layer_get_anchor(GTK_WINDOW(top),GTK_LAYER_SHELL_EDGE_LEFT)?left:
        gtk_layer_get_anchor(GTK_WINDOW(top),GTK_LAYER_SHELL_EDGE_RIGHT)?area.width-width-right:(area.width-width+left-right)/2;
    int origin_y=gtk_layer_get_anchor(GTK_WINDOW(top),GTK_LAYER_SHELL_EDGE_TOP)?upper:
        gtk_layer_get_anchor(GTK_WINDOW(top),GTK_LAYER_SHELL_EDGE_BOTTOM)?area.height-height-lower:(area.height-height+upper-lower)/2;
    int vx=0,vy=0;
    if (!gtk_widget_translate_coordinates(bar->root,top,0,0,&vx,&vy)) return;
    int vw=gtk_widget_get_allocated_width(bar->root),vh=gtk_widget_get_allocated_height(bar->root);
    if (vw<4 || vh<4) return;
    JsonBuilder *builder=json_builder_new();json_builder_begin_object(builder);
    GList *children=gtk_container_get_children(GTK_CONTAINER(bar->box));
    for (GList *it=children;it;it=it->next) {
        const char *address=g_object_get_data(G_OBJECT(it->data),"fusion-preview-address");
        TaskWindow *window=address?g_hash_table_lookup(bar->windows,address):NULL;
        int x=0,y=0;if (!window || !gtk_widget_translate_coordinates(window->image,top,0,0,&x,&y)) continue;
        int iw=gtk_widget_get_allocated_width(window->image),ih=gtk_widget_get_allocated_height(window->image);
        double size=MIN(21,MIN(MIN(iw,ih),MIN(vw,vh)));if(size<4)continue;
        double cx=CLAMP(x+iw/2.,vx+size/2.,vx+vw-size/2.);
        double cy=CLAMP(y+ih/2.,vy+size/2.,vy+vh-size/2.);
        json_builder_set_member_name(builder,address);json_builder_begin_array(builder);
        json_builder_add_double_value(builder,origin_x+cx-size/2.);json_builder_add_double_value(builder,origin_y+cy-size/2.);
        json_builder_add_double_value(builder,size);json_builder_add_double_value(builder,size);json_builder_end_array(builder);
    }
    g_list_free(children);json_builder_end_object(builder);
    JsonNode *node=json_builder_get_root(builder);JsonGenerator *generator=json_generator_new();json_generator_set_root(generator,node);
    char *windows=json_generator_to_data(generator,NULL);gint64 now=g_get_monotonic_time();
    char *contents=g_strdup_printf("{\"time_us\":%" G_GINT64_FORMAT ",\"windows\":%s}\n",now,windows);
    /* Refresh the heartbeat once per second; geometry changes publish at once. */
    const char *previous=bar->target_contents?strstr(bar->target_contents,"\"windows\":"):NULL;
    const char *next=strstr(contents,"\"windows\":");
    if (!previous || strcmp(previous,next) || now-bar->published>=G_USEC_PER_SEC) {
        if (!bar->target_path) {
            char *name=g_strdup_printf("xetal-waybar-targets-%d.json",bar->monitor);
            bar->target_path=g_build_filename(bar->target_dir,name,NULL);g_free(name);
        }
        if (g_file_set_contents_full(bar->target_path,contents,-1,G_FILE_SET_CONTENTS_CONSISTENT,0600,NULL)) {
            g_free(bar->target_contents);bar->target_contents=g_strdup(contents);bar->published=now;
        }
    }
    g_free(contents);g_free(windows);json_node_free(node);g_object_unref(generator);g_object_unref(builder);
}
static void targets_allocated(GtkWidget *widget,GtkAllocation *allocation,gpointer data) { publish_targets(data); }
static void completed(GObject *source, GAsyncResult *result, gpointer data) {
    Taskbar *bar = data; GError *error = NULL;
    Snapshot *snapshot = g_task_propagate_pointer(G_TASK(result), &error);
    bar->loading = FALSE;
    if (bar->alive && snapshot) {
        JsonParser *clients = json_parser_new(), *monitors = json_parser_new(), *active = json_parser_new();
        gboolean valid = json_parser_load_from_data(clients, snapshot->clients, -1, NULL) &&
                         json_parser_load_from_data(monitors, snapshot->monitors, -1, NULL) &&
                         json_parser_load_from_data(active, snapshot->active, -1, NULL);
        JsonNode *c = json_parser_get_root(clients), *m = json_parser_get_root(monitors), *a = json_parser_get_root(active);
        if (valid && c && m && a && JSON_NODE_HOLDS_ARRAY(c) && JSON_NODE_HOLDS_ARRAY(m) && JSON_NODE_HOLDS_OBJECT(a)) {
            GtkWidget *top = gtk_widget_get_toplevel(bar->root);
            GdkMonitor *monitor = gtk_layer_is_layer_window(GTK_WINDOW(top)) ? gtk_layer_get_monitor(GTK_WINDOW(top)) : NULL;
            if (!monitor && gtk_widget_get_realized(top))
                monitor = gdk_display_get_monitor_at_window(gtk_widget_get_display(top), gtk_widget_get_window(top));
            if (monitor) {
                GdkRectangle area; gdk_monitor_get_geometry(monitor, &area);
                int id = monitor_id(json_node_get_array(m), area.x, area.y);
                if (id >= 0) {
                    if (bar->monitor!=id) { clear_targets(bar);bar->monitor=id; }
                    g_free(bar->active);bar->active=g_strdup(string_member(json_node_get_object(a),"address"));
                    reconcile(bar, json_node_get_array(c), id); bar->ready = TRUE;
                    gtk_scrolled_window_set_max_content_width(GTK_SCROLLED_WINDOW(bar->root), MAX(120, area.width/2));
                    update_visibility(bar);
                    publish_targets(bar);
                }
            }
        }
        g_object_unref(clients); g_object_unref(monitors); g_object_unref(active);
    }
    /* A temporarily unavailable compositor retains the last known app buttons.
     * A failed request never looks like every app closed. */
    if (snapshot) snapshot_free(snapshot);
    g_clear_error(&error); release(bar);
}
static void refresh_style(Taskbar *bar) {
    if (bar->styled && gdk_rgba_equal(&bar->style_accent, &bar->settings.accent)) return;
    char *accent = gdk_rgba_to_string(&bar->settings.accent);
    char *style = g_strdup_printf(
        "#running-apps, #running-apps viewport {background:transparent; border:0; padding:0; margin:0;}"
        "#running-apps button.running-task {padding:0 2px; margin:0 1px; min-width:0; border-radius:6px;"
        " background-image:none; background-color:transparent; border:1px solid alpha(currentColor,0.2); box-shadow:none;"
        " transition:background-color 180ms ease, border-color 180ms ease;}"
        "#running-apps button.running-task:hover {background-color:alpha(currentColor,0.12); border-color:alpha(currentColor,0.6);}"
        "#running-apps button.running-task.active {background-color:alpha(%s,0.18); border-color:alpha(%s,0.45);"
        " box-shadow:inset 0 -2px alpha(%s,0.75);}"
        "#running-apps button.running-task:focus {border-color:currentColor;}"
        "#running-apps button.running-task.dragging {background-color:alpha(%s,0.07); border-color:alpha(%s,0.35); box-shadow:none;}"
        "#running-apps button.running-task > box {transition:opacity 180ms ease;}"
        "#running-apps button.running-task.dragging > box {opacity:0.28;}", accent, accent, accent, accent, accent);
    GtkCssProvider *css = g_object_get_data(G_OBJECT(bar->root), "taskbar-css");
    gtk_css_provider_load_from_data(css, style, -1, NULL);
    g_free(style);
    /* Waybar loads the selected bar theme at GTK's user priority. Scope the
     * feedback above it so textured and high-contrast workspace buttons also
     * show the destination, without replacing their ordinary artwork. */
    style = g_strdup_printf(
        "@keyframes fusion-workspace-arrive {from {opacity:0.3;} to {opacity:1;}}"
        "#workspaces button.workspace-app.arriving {animation:fusion-workspace-arrive 160ms ease-out;}"
        "#workspaces button.workspace-app image {transition:opacity 120ms ease-out;}"
        "#workspaces button.workspace-app.dragging image {opacity:0.28;}"
        "#workspaces button.workspace-drop-hover, #workspaces button.workspace-drop-landed {"
        " background-image:linear-gradient(alpha(%s,0.22),alpha(%s,0.22)); border-color:%s;"
        " box-shadow:inset 0 0 0 1px alpha(black,0.55),inset 0 0 0 2px %s,inset 0 -4px %s;"
        " transition:border-color 100ms ease-out,box-shadow 100ms ease-out;}"
        "#workspaces button.workspace-drop-landed {background-image:linear-gradient(alpha(%s,0.4),alpha(%s,0.4));}",
        accent, accent, accent, accent, accent, accent, accent);
    gtk_css_provider_load_from_data(bar->workspace_css, style, -1, NULL);
    bar->style_accent = bar->settings.accent;bar->styled = TRUE;
    g_free(style);g_free(accent);
}
static gboolean refresh(gpointer data) {
    Taskbar *bar = data;
    gboolean was_embedded = bar->settings.enabled;
    bar_minimize_load(&bar->settings);
    refresh_style(bar);
    GHashTableIter iter; gpointer value; g_hash_table_iter_init(&iter, bar->windows);
    while (g_hash_table_iter_next(&iter, NULL, &value)) present(value);
    update_visibility(bar);
    publish_targets(bar);
    /* Waybar rebuilds native task children on compositor events. Coalesce those
     * changes and use a slow recovery read while the workspace row is idle. */
    gint64 now = g_get_monotonic_time();
    gboolean workspace_update = g_object_get_data(G_OBJECT(bar->root), "fusion-workspaces") &&
        (was_embedded != bar->settings.enabled || g_object_get_data(G_OBJECT(bar->root), "fusion-workspaces-dirty") ||
         now - bar->last_snapshot >= 5 * G_USEC_PER_SEC);
    if ((bar->settings.enabled || workspace_update) && !bar->loading && !bar->drag_context && bar->socket) {
        g_object_set_data(G_OBJECT(bar->root), "fusion-workspaces-dirty", NULL);
        bar->last_snapshot = now;
        bar->loading = TRUE; ++bar->refs;
        GTask *task = g_task_new(NULL, bar->cancel, completed, bar);
        g_task_set_task_data(task, bar, NULL); g_task_run_in_thread(task, read_snapshot); g_object_unref(task);
    }
    return G_SOURCE_CONTINUE;
}
static gboolean scroll(GtkWidget *widget, GdkEventScroll *event, gpointer data) {
    GtkAdjustment *adjustment = gtk_scrolled_window_get_hadjustment(GTK_SCROLLED_WINDOW(widget));
    double x = 0, y = 0;
    if (!gdk_event_get_scroll_deltas((GdkEvent *)event, &x, &y)) y = event->direction == GDK_SCROLL_UP || event->direction == GDK_SCROLL_LEFT ? -1 : 1;
    gtk_adjustment_set_value(adjustment, gtk_adjustment_get_value(adjustment)+(x ? x : y)*50);
    return TRUE;
}

void *wbcffi_init(const wbcffi_init_info *info, const wbcffi_config_entry *entries, size_t length) {
    Taskbar *bar = g_new0(Taskbar, 1); bar->refs = 1; bar->alive = TRUE;bar->monitor=-1;bar->order_monitor=-1;
    bar->order = g_hash_table_new_full(g_str_hash,g_str_equal,g_free,NULL);
    bar->cancel = g_cancellable_new(); bar_minimize_init(&bar->settings);
    bar->windows = g_hash_table_new_full(g_str_hash, g_str_equal, NULL, free_window);
    bar->icons = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, g_object_unref);
    bar->catalog = g_hash_table_new_full(g_str_hash,g_str_equal,g_free,(GDestroyNotify)json_object_unref);
    bar->app_helper = g_build_filename(g_get_home_dir(),".config/hypr/launcher/bar.py",NULL);
    bar->activate = g_build_filename(g_get_home_dir(), ".config/hypr/scripts/activate-window.py", NULL);
    for (size_t i = 0; i < length; ++i) if (!strcmp(entries[i].key, "activate") || !strcmp(entries[i].key, "helper")) {
        JsonParser *parser = json_parser_new();
        if (json_parser_load_from_data(parser, entries[i].value, -1, NULL)) {
            JsonNode *node = json_parser_get_root(parser);
            if (node && json_node_get_value_type(node) == G_TYPE_STRING) {
                char **target=!strcmp(entries[i].key,"helper")?&bar->app_helper:&bar->activate;
                g_free(*target);*target=g_strdup(json_node_get_string(node));
            }
        }
        g_object_unref(parser);
    }
    const char *runtime = g_getenv("XDG_RUNTIME_DIR"), *signature = g_getenv("HYPRLAND_INSTANCE_SIGNATURE");
    if (runtime && signature && !strchr(signature, '/')) {
        bar->socket = g_build_filename(runtime, "hypr", signature, ".socket.sock", NULL);
        bar->target_dir = g_build_filename(runtime,"hypr",signature,NULL);
    }
    bar->root = gtk_scrolled_window_new(NULL, NULL); gtk_widget_set_name(bar->root, "running-apps");
    task_drop_attach(bar);
    gtk_widget_set_no_show_all(bar->root, TRUE);
    gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(bar->root), GTK_POLICY_EXTERNAL, GTK_POLICY_NEVER);
    gtk_scrolled_window_set_propagate_natural_width(GTK_SCROLLED_WINDOW(bar->root), TRUE);
    gtk_scrolled_window_set_max_content_width(GTK_SCROLLED_WINDOW(bar->root), 640);
    bar->box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 2);
    strip_motion_init(&bar->motion, bar->box, motion_settled, bar);
    gtk_container_add(GTK_CONTAINER(bar->root), bar->box); gtk_widget_show(bar->box);
    gtk_container_add(info->get_root_widget(info->obj), bar->root);
    g_signal_connect(bar->root, "scroll-event", G_CALLBACK(scroll), bar);
    g_signal_connect(bar->root,"size-allocate",G_CALLBACK(targets_allocated),bar);
    GtkCssProvider *css = gtk_css_provider_new();
    bar->workspace_css = gtk_css_provider_new();
    gtk_style_context_add_provider_for_screen(gtk_widget_get_screen(bar->root),
        GTK_STYLE_PROVIDER(bar->workspace_css), GTK_STYLE_PROVIDER_PRIORITY_USER+1);
    gtk_style_context_add_provider_for_screen(gtk_widget_get_screen(bar->root), GTK_STYLE_PROVIDER(css), GTK_STYLE_PROVIDER_PRIORITY_APPLICATION+3);
    g_object_set_data_full(G_OBJECT(bar->root), "taskbar-css", css, g_object_unref);
    load_icons(bar); bar->apps = g_app_info_monitor_get();
    bar->apps_handler = g_signal_connect(bar->apps, "changed", G_CALLBACK(apps_changed), bar);
    char *directory=g_path_get_dirname(bar->app_helper);GFile *file=g_file_new_for_path(directory);
    bar->app_monitor=g_file_monitor_directory(file,G_FILE_MONITOR_WATCH_MOVES,NULL,NULL);
    if(bar->app_monitor) g_signal_connect(bar->app_monitor,"changed",G_CALLBACK(catalog_changed),bar);
    g_object_unref(file);g_free(directory);load_catalog(bar);
    bar->timer = g_timeout_add(350, refresh, bar); refresh(bar); return bar;
}
void wbcffi_deinit(void *instance) {
    Taskbar *bar = instance; bar->alive = FALSE;
    g_hash_table_unref(workspace_rows(bar));
    if(bar->drag_context)gtk_drag_cancel(bar->drag_context);
    strip_motion_stop(&bar->motion);
    g_clear_pointer(&bar->drag_original,g_ptr_array_unref);
    task_drop_clear(bar);
    if(bar->drag_scroll_timer)g_source_remove(bar->drag_scroll_timer);
    g_clear_object(&bar->drag_context);
    clear_targets(bar);
    xetal_popup_close(&bar->menu);
    g_source_remove(bar->timer); g_cancellable_cancel(bar->cancel);
    g_signal_handler_disconnect(bar->apps, bar->apps_handler); g_object_unref(bar->apps);
    if(bar->app_monitor) {g_file_monitor_cancel(bar->app_monitor);g_object_unref(bar->app_monitor);}
    g_hash_table_unref(bar->windows); g_hash_table_unref(bar->icons);g_hash_table_unref(bar->catalog);
    GtkCssProvider *css = g_object_get_data(G_OBJECT(bar->root), "taskbar-css");
    gtk_style_context_remove_provider_for_screen(gtk_widget_get_screen(bar->root), GTK_STYLE_PROVIDER(bar->workspace_css));
    g_object_unref(bar->workspace_css);
    gtk_style_context_remove_provider_for_screen(gtk_widget_get_screen(bar->root), GTK_STYLE_PROVIDER(css));
    gtk_widget_destroy(bar->root); g_object_unref(bar->settings.css); release(bar);
}
void wbcffi_update(void *instance) {}
void wbcffi_refresh(void *instance, int signal) { refresh(instance); }
