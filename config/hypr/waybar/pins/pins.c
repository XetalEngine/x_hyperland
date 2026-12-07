/* Session-local, native Waybar app pins. GTK owns pointer/keyboard DnD;
 * the Python launcher owns shortcuts and atomically saves the shared order. */
#include "waybar_cffi_module.h"
#include "../options/popup.h"
#include "../app_icon.h"
#include "../button_strip_motion.h"
#include <json-glib/json-glib.h>
#include <string.h>

const size_t wbcffi_version = 2;

typedef struct Pin Pin;

typedef struct {
    int refs;
    gboolean alive, loading, pending;
    guint refresh_id, saves, revision;
    GdkDragContext *drag;
    Pin *preview;
    int original_index;
    GtkWidget *marker;
    gboolean marker_right;
    StripMotion motion;
    GtkWidget *box, *menu;
    GFileMonitor *monitor;
    GAppInfoMonitor *apps;
    gulong apps_handler;
    char *helper, *snapshot;
} Pins;

struct Pin {
    Pins *owner;
    Pins *destination;
    GtkWidget *button;
    char *id, *name;
    double press_x, press_y;
    gboolean dragged;
};

typedef struct { Pins *owner; char *action, *id; } Action;
typedef struct { Pins *owner; gboolean listing, move; guint revision; } Request;

static void schedule(Pins *p);
static void render(Pins *p, const char *text);

static Pins *retain(Pins *p) { p->refs++; return p; }
static void release(Pins *p) {
    if (--p->refs) return;
    g_free(p->helper); g_free(p->snapshot); g_free(p);
}

static void completed(GObject *source, GAsyncResult *result, gpointer data) {
    Request *request = data;
    Pins *p = request->owner;
    gchar *out = NULL, *err = NULL;
    GError *error = NULL;
    gboolean ok = g_subprocess_communicate_utf8_finish(G_SUBPROCESS(source), result, &out, &err, &error)
                  && g_subprocess_get_successful(G_SUBPROCESS(source));
    if (p->alive) {
        if (request->move) p->saves--;
        if (request->listing) {
            p->loading = FALSE;
            if (request->revision != p->revision) p->pending = TRUE;
            else if (ok && out && g_strcmp0(out, p->snapshot)) {
                if (p->drag || p->preview || p->saves || p->menu) p->pending = TRUE;
                else render(p, out);
            }
        } else p->pending = TRUE;
        if (!ok) g_warning("Xetal bar pins: %s", error ? error->message : (err ? err : "request failed"));
        if (p->pending) schedule(p);
    }
    g_clear_error(&error); g_free(out); g_free(err);
    g_object_unref(source); release(p); g_free(request);
}

static void invoke(Pins *p, const char *action, const char *id, const char *target, const char *side) {
    const char *argv[] = {"python3", p->helper, action, id, target, side, NULL};
    GError *error = NULL;
    GSubprocess *child = g_subprocess_newv(argv, G_SUBPROCESS_FLAGS_STDOUT_PIPE | G_SUBPROCESS_FLAGS_STDERR_PIPE, &error);
    if (!child) {
        if (!strcmp(action, "list")) p->loading = FALSE;
        if (!strcmp(action, "move")) { g_clear_pointer(&p->snapshot, g_free); schedule(p); }
        g_warning("Xetal bar pins: %s", error->message); g_clear_error(&error); return;
    }
    Request *request = g_new0(Request, 1);
    request->owner = retain(p); request->listing = !strcmp(action, "list");
    request->move = !strcmp(action, "move");
    if (request->move) {
        p->saves++;
        p->revision++;
        g_clear_pointer(&p->snapshot, g_free);
    }
    request->revision = p->revision;
    g_subprocess_communicate_utf8_async(child, NULL, NULL, completed, request);
}

static gboolean refresh(gpointer data) {
    Pins *p = data;
    p->refresh_id = 0;
    if (!p->alive) return G_SOURCE_REMOVE;
    if (p->loading || p->drag || p->preview || p->saves || p->menu) { p->pending = TRUE; return G_SOURCE_REMOVE; }
    p->pending = FALSE; p->loading = TRUE;
    invoke(p, "list", NULL, NULL, NULL);
    return G_SOURCE_REMOVE;
}

static void schedule(Pins *p) {
    if (p->alive && !p->refresh_id) p->refresh_id = g_timeout_add(100, refresh, p);
}

static void changed(GFileMonitor *monitor, GFile *file, GFile *other, GFileMonitorEvent event, gpointer data) {
    char *name = g_file_get_basename(file);
    char *destination = other ? g_file_get_basename(other) : NULL;
    if (!g_strcmp0(name, "bar-pins.json") || !g_strcmp0(name, "shortcuts.json") || !g_strcmp0(name, "bar-apps.json")
            || !g_strcmp0(destination, "bar-pins.json") || !g_strcmp0(destination, "shortcuts.json")
            || !g_strcmp0(destination, "bar-apps.json")) schedule(data);
    g_free(name); g_free(destination);
}

static void apps_changed(GAppInfoMonitor *monitor, gpointer data) { schedule(data); }

static void free_pin(gpointer data) {
    Pin *pin = data;
    g_free(pin->id); g_free(pin->name); g_free(pin);
}

static void clicked(GtkButton *button, gpointer data) {
    Pin *pin = data;
    if (!pin->dragged) invoke(pin->owner, "launch", pin->id, NULL, NULL);
}

static int pin_position(Pin *pin) {
    int position = 0;
    gtk_container_child_get(GTK_CONTAINER(pin->owner->box), pin->button,
                            "position", &position, NULL);
    return position;
}

static void mark_slot(Pins *p, GtkWidget *button, gboolean right) {
    if (p->marker == button && (!button || p->marker_right == right)) return;
    p->marker_right = right;
    if (p->marker) {
        GtkStyleContext *style = gtk_widget_get_style_context(p->marker);
        gtk_style_context_remove_class(style, "drop-before");
        gtk_style_context_remove_class(style, "drop-after");
    }
    p->marker = button;
    if (button)
        gtk_style_context_add_class(gtk_widget_get_style_context(button),
                                    right ? "drop-after" : "drop-before");
}

static void finish_preview(Pin *source, gboolean commit) {
    Pins *p = source->destination;
    if (!p) return;
    if (p->alive && p->preview) {
        Pin *pin = p->preview;
        if (pin_position(pin) != p->original_index) {
            if (commit) {
                /* Save relative to a real neighbor in the previewed order.
                 * The destination under the pointer is now our own placeholder. */
                GList *children = gtk_container_get_children(GTK_CONTAINER(p->box));
                GList *slot = g_list_find(children, pin->button);
                GList *neighbor = slot->prev ? slot->prev : slot->next;
                if (neighbor) {
                    Pin *other = g_object_get_data(G_OBJECT(neighbor->data), "pin");
                    invoke(p, "move", pin->id, other->id, slot->prev ? "after" : "before");
                }
                g_list_free(children);
            } else {
                gtk_box_reorder_child(GTK_BOX(p->box), pin->button, p->original_index);
                p->motion.pending = TRUE;
            }
        }
        gtk_style_context_remove_class(gtk_widget_get_style_context(pin->button), "dragging");
        p->preview = NULL;
        mark_slot(p, NULL, FALSE);
        if (p->pending) schedule(p);
    }
    source->destination = NULL;
    release(p);
}

static void drag_begin(GtkWidget *widget, GdkDragContext *context, gpointer data) {
    Pin *pin = data;
    pin->dragged = TRUE;
    pin->owner->drag = g_object_ref(context);
    GtkStyleContext *style = gtk_widget_get_style_context(widget);
    /* Read the same theme accent used by the insertion line. */
    gtk_style_context_save(style);
    gtk_style_context_add_class(style, "drop-before");
    GdkRGBA *border = NULL, accent;
    gtk_style_context_get(style, gtk_widget_get_state_flags(widget), "border-left-color", &border, NULL);
    gtk_style_context_restore(style);
    gtk_style_context_get_color(style, gtk_widget_get_state_flags(widget), &accent);
    if (border && border->alpha > 0) accent = *border;
    if (border) gdk_rgba_free(border);
    strip_drag_tile(widget, context, pin->press_x, pin->press_y, accent);
    gtk_style_context_add_class(style, "dragging");
}

static void drag_end(GtkWidget *widget, GdkDragContext *context, gpointer data) {
    Pin *pin = data;
    finish_preview(pin, FALSE);
    gtk_style_context_remove_class(gtk_widget_get_style_context(widget), "dragging");
    g_clear_object(&pin->owner->drag);
    if (pin->owner->alive) schedule(pin->owner);
}

static gboolean drag_failed(GtkWidget *widget, GdkDragContext *context, GtkDragResult result, gpointer data) {
    /* The strip animates the return itself. */
    return TRUE;
}

static void drag_get(GtkWidget *widget, GdkDragContext *context, GtkSelectionData *selection,
                     guint info, guint time, gpointer data) {
    Pin *pin = data;
    gtk_selection_data_set(selection, gtk_selection_data_get_target(selection), 8,
                           (const guchar *)pin->id, (gint)strlen(pin->id));
}

static Pin *drag_source(GdkDragContext *context) {
    GtkWidget *button = gtk_drag_get_source_widget(context);
    Pin *source = button ? g_object_get_data(G_OBJECT(button), "pin") : NULL;
    return source && source->owner->alive && source->owner->drag ? source : NULL;
}

static gboolean preview_at(Pin *source, Pins *p, int x) {
    if (source->destination != p) {
        finish_preview(source, FALSE);
        GList *children = gtk_container_get_children(GTK_CONTAINER(p->box));
        for (GList *it = children; it; it = it->next) {
            Pin *pin = g_object_get_data(G_OBJECT(it->data), "pin");
            if (strcmp(pin->id, source->id) == 0) {
                p->preview = pin;
                p->original_index = pin_position(pin);
                source->destination = retain(p);
                gtk_style_context_add_class(gtk_widget_get_style_context(pin->button), "dragging");
                break;
            }
        }
        g_list_free(children);
        if (!source->destination) return FALSE;
    }
    if (p->motion.pending) return TRUE;
    GList *children = gtk_container_get_children(GTK_CONTAINER(p->box));
    gboolean rtl = gtk_widget_get_direction(p->box) == GTK_TEXT_DIR_RTL;
    /* Use midpoints of the final slots, including spacing at either edge. */
    int index = 0, from = pin_position(p->preview);
    for (GList *it = children; it; it = it->next) {
        StripSlot *slot = strip_slot(it->data);
        if (!slot->ready) { g_list_free(children); return FALSE; }
        double center = slot->target.x + slot->target.width / 2.;
        if (rtl ? x > center : x < center) break;
        index++;
    }
    if (index > from) index--;
    if (index != from) {
        gtk_box_reorder_child(GTK_BOX(p->box), p->preview->button, index);
        p->motion.pending = TRUE;
    }
    StripSlot *hover = strip_slot(p->preview->button);
    gboolean right = index == from ? x >= hover->target.x + hover->target.width / 2. : (index > from) != rtl;
    mark_slot(p, p->preview->button, right);
    g_list_free(children);
    return TRUE;
}

static gboolean drag_motion(GtkWidget *widget, GdkDragContext *context, gint x, gint y,
                            guint time, gpointer data) {
    Pin *source = drag_source(context);
    gboolean valid = source && preview_at(source, data, x);
    gdk_drag_status(context, valid ? GDK_ACTION_MOVE : 0, time);
    return valid;
}

static void drag_leave(GtkWidget *widget, GdkDragContext *context, guint time, gpointer data) {
    mark_slot(data, NULL, FALSE);
}

static void drag_received(GtkWidget *widget, GdkDragContext *context, gint x, gint y,
                          GtkSelectionData *selection, guint info, guint time, gpointer data) {
    Pins *p = data;
    Pin *source = drag_source(context);
    gboolean valid = source && gtk_selection_data_get_format(selection) == 8 &&
        gtk_selection_data_get_length(selection) == (gint)strlen(source->id) &&
        !memcmp(gtk_selection_data_get_data(selection), source->id, strlen(source->id)) &&
        x >= 0 && x < gtk_widget_get_allocated_width(widget) && preview_at(source, p, x);
    if (valid) finish_preview(source, TRUE);
    gtk_drag_finish(context, valid, FALSE, time);
}

static gboolean key_pressed(GtkWidget *widget, GdkEventKey *event, gpointer data) {
    ((Pin *)data)->dragged = FALSE;
    return FALSE;
}

static void free_action(gpointer data, GClosure *closure) {
    Action *action = data;
    release(action->owner); g_free(action->action); g_free(action->id); g_free(action);
}

static void menu_action(GtkMenuItem *item, gpointer data) {
    Action *action = data;
    if (action->owner->alive) invoke(action->owner, action->action, action->id, NULL, NULL);
}

static void add_action(GtkWidget *menu, Pin *pin, const char *label, const char *verb, gboolean enabled) {
    GtkWidget *item = gtk_menu_item_new_with_label(label);
    gtk_widget_set_sensitive(item, enabled);
    Action *action = g_new0(Action, 1);
    action->owner = retain(pin->owner); action->id = g_strdup(pin->id); action->action = g_strdup(verb);
    g_signal_connect_data(item, "activate", G_CALLBACK(menu_action), action, free_action, 0);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), item);
}

static void menu_closed(gpointer data) {
    Pins *p = data;
    schedule(p);
}

static gboolean button_press(GtkWidget *widget, GdkEventButton *event, gpointer data) {
    Pin *pin = data;
    if (event->button == 1) {
        pin->dragged = FALSE;
        pin->press_x = event->x;
        pin->press_y = event->y;
        return FALSE;
    }
    if (event->button != 3) return FALSE;
    Pins *p = pin->owner;
    GtkWidget *menu = gtk_menu_new();
    xetal_popup_track(menu, &p->menu, menu_closed, p);
    gboolean available = GPOINTER_TO_INT(g_object_get_data(G_OBJECT(widget), "available"));
    add_action(menu, pin, "Unpin from Waybar", "unpin", TRUE);
    add_action(menu, pin, "Change icon…", "icon", available);
    gtk_widget_show_all(menu);
    gtk_menu_popup_at_pointer(GTK_MENU(menu), (GdkEvent *)event);
    return TRUE;
}

static gboolean draw_drop(GtkWidget *widget, cairo_t *cr, gpointer data) {
    GtkStyleContext *style = gtk_widget_get_style_context(widget);
    gboolean before = gtk_style_context_has_class(style, "drop-before");
    if (!before && !gtk_style_context_has_class(style, "drop-after")) return FALSE;
    GdkRGBA *color = NULL;
    gtk_style_context_get(style, gtk_widget_get_state_flags(widget),
                          before ? "border-left-color" : "border-right-color", &color, NULL);
    if (!color) return FALSE;
    double x = before ? 2 : gtk_widget_get_allocated_width(widget)-2;
    double height = gtk_widget_get_allocated_height(widget);
    /* A solid insertion line stays visible on every theme, independently of
     * rounded button borders and background transitions. It changes no sizes. */
    color->alpha = 1;
    cairo_save(cr); gdk_cairo_set_source_rgba(cr, color); cairo_set_line_width(cr, 3);
    cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND);
    cairo_move_to(cr, x, 5); cairo_line_to(cr, x, height-5); cairo_stroke(cr);
    cairo_restore(cr); gdk_rgba_free(color); return FALSE;
}

static void render(Pins *p, const char *text) {
    JsonParser *parser = json_parser_new();
    if (!json_parser_load_from_data(parser, text, -1, NULL)
            || !JSON_NODE_HOLDS_ARRAY(json_parser_get_root(parser))) {
        g_warning("Xetal bar pins: invalid launcher response"); g_object_unref(parser); return;
    }
    GHashTable *existing = g_hash_table_new(g_str_hash, g_str_equal);
    GList *children = gtk_container_get_children(GTK_CONTAINER(p->box));
    for (GList *it = children; it; it = it->next) {
        Pin *pin = g_object_get_data(G_OBJECT(it->data), "pin");
        g_hash_table_insert(existing, pin->id, pin);
    }
    g_list_free(children);
    JsonArray *items = json_node_get_array(json_parser_get_root(parser));
    static GtkTargetEntry targets[] = {{"application/x-xetal-bar-pin", GTK_TARGET_SAME_APP, 0}};
    for (guint i = 0; i < json_array_get_length(items); i++) {
        JsonObject *item = json_array_get_object_element(items, i);
        const char *id = json_object_get_string_member(item, "id");
        Pin *pin = g_hash_table_lookup(existing, id);
        if (pin) {
            g_hash_table_remove(existing, id);
        } else {
            pin = g_new0(Pin, 1);
            pin->owner = p;
            pin->id = g_strdup(id);
            GtkWidget *button = gtk_button_new();
            pin->button = button;
            gtk_style_context_add_class(gtk_widget_get_style_context(button), "pin");
            gtk_widget_set_name(button, id);
            gtk_container_add(GTK_CONTAINER(button), gtk_image_new());
            gtk_box_pack_start(GTK_BOX(p->box), button, FALSE, FALSE, 0);
            g_object_set_data_full(G_OBJECT(button), "pin", pin, free_pin);
            gtk_drag_source_set(button, GDK_BUTTON1_MASK, targets, 1, GDK_ACTION_MOVE);
            g_signal_connect_after(button, "draw", G_CALLBACK(draw_drop), pin);
            g_signal_connect(button, "clicked", G_CALLBACK(clicked), pin);
            g_signal_connect(button, "button-press-event", G_CALLBACK(button_press), pin);
            g_signal_connect(button, "key-press-event", G_CALLBACK(key_pressed), pin);
            g_signal_connect(button, "drag-begin", G_CALLBACK(drag_begin), pin);
            g_signal_connect(button, "drag-end", G_CALLBACK(drag_end), pin);
            g_signal_connect(button, "drag-failed", G_CALLBACK(drag_failed), pin);
            g_signal_connect(button, "drag-data-get", G_CALLBACK(drag_get), pin);
        }
        g_free(pin->name);
        pin->name = g_strdup(json_object_get_string_member(item, "name"));
        gboolean available = json_object_get_boolean_member(item, "available");
        g_object_set_data(G_OBJECT(pin->button), "available", GINT_TO_POINTER(available));
        char *tip = g_strdup_printf("%s%s\nClick to open · Drag to reorder · Right-click for options",
                                    pin->name, available ? "" : " (unavailable)");
        gtk_widget_set_tooltip_text(pin->button, tip);
        g_free(tip);
        GIcon *icon = fusion_app_icon(json_object_get_string_member(item, "icon"));
        fusion_app_image(gtk_bin_get_child(GTK_BIN(pin->button)), icon);
        g_object_unref(icon);
        if (pin_position(pin) != (int)i) gtk_box_reorder_child(GTK_BOX(p->box), pin->button, i);
    }
    GHashTableIter iter;
    gpointer value;
    g_hash_table_iter_init(&iter, existing);
    while (g_hash_table_iter_next(&iter, NULL, &value)) {
        Pin *pin = value;
        g_hash_table_iter_remove(&iter);
        gtk_widget_destroy(pin->button);
    }
    g_hash_table_unref(existing);
    gtk_widget_show_all(p->box);
    GtkStyleContext *style = gtk_widget_get_style_context(p->box);
    if (json_array_get_length(items)) gtk_style_context_remove_class(style, "empty");
    else gtk_style_context_add_class(style, "empty");
    g_free(p->snapshot); p->snapshot = g_strdup(text);
    g_object_unref(parser);
}

void *wbcffi_init(const wbcffi_init_info *info, const wbcffi_config_entry *entries, size_t length) {
    Pins *p = g_new0(Pins, 1);
    p->refs = 1; p->alive = TRUE;
    p->helper = g_build_filename(g_get_home_dir(), ".config/hypr/launcher/bar.py", NULL);
    /* Optional helper is useful for an isolated widget test; production uses the default. */
    for (size_t i = 0; i < length; i++) if (!strcmp(entries[i].key, "helper")) {
        JsonParser *parser = json_parser_new();
        if (json_parser_load_from_data(parser, entries[i].value, -1, NULL)) {
            const char *value = json_node_get_string(json_parser_get_root(parser));
            if (value) { g_free(p->helper); p->helper = g_strdup(value); }
        }
        g_object_unref(parser);
    }
    p->box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 2);
    gtk_widget_set_name(p->box, "xetal-pins");
    gtk_style_context_add_class(gtk_widget_get_style_context(p->box), "empty");
    strip_motion_init(&p->motion, p->box, NULL, NULL);
    /* A stable destination keeps receiving motion while the buttons slide. */
    static GtkTargetEntry targets[] = {{"application/x-xetal-bar-pin", GTK_TARGET_SAME_APP, 0}};
    gtk_drag_dest_set(p->box, GTK_DEST_DEFAULT_DROP, targets, 1, GDK_ACTION_MOVE);
    g_signal_connect(p->box, "drag-motion", G_CALLBACK(drag_motion), p);
    g_signal_connect(p->box, "drag-leave", G_CALLBACK(drag_leave), p);
    g_signal_connect(p->box, "drag-data-received", G_CALLBACK(drag_received), p);
    gtk_container_add(info->get_root_widget(info->obj), p->box);
    char *directory = g_path_get_dirname(p->helper);
    GFile *file = g_file_new_for_path(directory);
    p->monitor = g_file_monitor_directory(file, G_FILE_MONITOR_WATCH_MOVES, NULL, NULL);
    if (p->monitor) g_signal_connect(p->monitor, "changed", G_CALLBACK(changed), p);
    g_object_unref(file); g_free(directory);
    p->apps = g_app_info_monitor_get();
    p->apps_handler = g_signal_connect(p->apps, "changed", G_CALLBACK(apps_changed), p);
    schedule(p);
    return p;
}

void wbcffi_deinit(void *instance) {
    Pins *p = instance;
    if (!p) return;
    p->alive = FALSE;
    if (p->drag) {
        GtkWidget *button = gtk_drag_get_source_widget(p->drag);
        Pin *pin = button ? g_object_get_data(G_OBJECT(button), "pin") : NULL;
        if (pin) finish_preview(pin, FALSE);
        gtk_drag_cancel(p->drag);
        g_clear_object(&p->drag);
    }
    strip_motion_stop(&p->motion);
    if (p->refresh_id) g_source_remove(p->refresh_id);
    if (p->monitor) { g_file_monitor_cancel(p->monitor); g_object_unref(p->monitor); }
    g_signal_handler_disconnect(p->apps, p->apps_handler); g_object_unref(p->apps);
    xetal_popup_close(&p->menu);
    gtk_widget_destroy(p->box);
    release(p);
}

void wbcffi_update(void *instance) { schedule(instance); }
void wbcffi_refresh(void *instance, int signal) { schedule(instance); }
