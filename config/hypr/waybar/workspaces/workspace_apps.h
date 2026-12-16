/* Waybar rebuilds its native icon children when a window changes. Keep the
 * draggable buttons beside that content, keyed by the same client as the app
 * strip, so a title/focus update cannot replace a grabbed window. */
#pragma once

static GHashTable *workspace_rows(Taskbar *bar) {
    GHashTable *rows = g_hash_table_new(g_str_hash, g_str_equal);
    GtkWidget *strip = g_object_get_data(G_OBJECT(bar->root), "fusion-workspaces");
    if (!strip) return rows;
    GList *buttons = gtk_container_get_children(GTK_CONTAINER(strip));
    for (GList *it = buttons; it; it = it->next) {
        GtkWidget *row = g_object_get_data(G_OBJECT(it->data), "fusion-workspace-apps");
        const char *selector = g_object_get_data(G_OBJECT(it->data), "fusion-workspace-selector");
        if (!row || !selector) continue;
        gboolean inline_apps = bar->alive && !bar->settings.enabled;
        g_object_set_data(G_OBJECT(row), "fusion-apps-ready", GINT_TO_POINTER(inline_apps));
        if (inline_apps) g_hash_table_insert(rows, (gpointer)selector, row);
    }
    g_list_free(buttons);
    return rows;
}

static gboolean workspace_app_press(GtkWidget *widget, GdkEventButton *event, gpointer data) {
    TaskWindow *window = data;
    window->dragged = FALSE;
    window->press_x = event->x;
    window->press_y = event->y;
    if (event->button == GDK_BUTTON_PRIMARY) return FALSE;
    if (event->button == GDK_BUTTON_SECONDARY) return app_press(widget, event, window);
    if (event->type == GDK_BUTTON_PRESS) activate(GTK_BUTTON(widget), window);
    return TRUE;
}

static void workspace_app_drag_begin(GtkWidget *widget, GdkDragContext *context, gpointer data) {
    TaskWindow *window = data;
    Taskbar *bar = window->owner;
    window->dragged = TRUE;
    bar->drag_button = widget;
    bar->drag_context = g_object_ref(context);
    offer_workspace_move(window, widget);
    fusion_preview_destroy(widget, NULL);
    strip_drag_tile(widget, context, window->press_x, window->press_y, bar->settings.accent);
    gtk_style_context_add_class(gtk_widget_get_style_context(widget), "dragging");
}

static void workspace_app_drag_end(GtkWidget *widget, GdkDragContext *context, gpointer data) {
    Taskbar *bar = ((TaskWindow *)data)->owner;
    gtk_style_context_remove_class(gtk_widget_get_style_context(widget), "dragging");
    g_object_set_data(G_OBJECT(widget), FUSION_WINDOW_DRAG, NULL);
    if (bar->drag_button == widget) {
        bar->drag_button = NULL;
        g_clear_object(&bar->drag_context);
        g_object_set_data(G_OBJECT(bar->root), "fusion-workspaces-dirty", GINT_TO_POINTER(1));
    }
}

static void workspace_app_destroyed(GtkWidget *widget, gpointer data) {
    TaskWindow *window = data;
    if (window->owner->drag_button == widget && window->owner->drag_context) {
        gtk_drag_cancel(window->owner->drag_context);
        workspace_app_drag_end(widget, NULL, window);
    }
    window->tile = NULL;
    g_signal_handlers_disconnect_by_data(widget, window);
}

static GtkWidget *workspace_app_new(TaskWindow *window, GtkWidget *row) {
    GtkWidget *button = gtk_button_new();
    GtkWidget *image = gtk_image_new();
    GIcon *icon = window_icon(window);
    fusion_app_image(image, icon);
    g_object_unref(icon);
    gtk_container_add(GTK_CONTAINER(button), image);
    GtkStyleContext *style = gtk_widget_get_style_context(button);
    gtk_style_context_add_class(style, "taskbar-window");
    gtk_style_context_add_class(style, "workspace-app");
    if (window->owner->ready && strip_animations_enabled(row))
        gtk_style_context_add_class(style, "arriving");
    g_object_set_data_full(G_OBJECT(button), "fusion-preview-address", g_strdup(window->address), g_free);
    xetal_set_window_close_target(button, window->owner->activate, window->address, window->pid, window->stable_id);
    atk_object_set_description(gtk_widget_get_accessible(button),
        fusion_gtk_text("Click to focus this window. Drag it to another workspace to move it."));
    GtkTargetEntry target = {FUSION_WINDOW_DRAG, GTK_TARGET_SAME_APP, 0};
    gtk_drag_source_set(button, GDK_BUTTON1_MASK, &target, 1, GDK_ACTION_MOVE);
    g_signal_connect(button, "button-press-event", G_CALLBACK(workspace_app_press), window);
    g_signal_connect(button, "popup-menu", G_CALLBACK(app_keyboard_menu), window);
    g_signal_connect(button, "clicked", G_CALLBACK(activate), window);
    g_signal_connect(button, "key-press-event", G_CALLBACK(task_drag_key), window);
    g_signal_connect(button, "enter-notify-event", G_CALLBACK(task_drag_enter), window);
    g_signal_connect(button, "drag-begin", G_CALLBACK(workspace_app_drag_begin), window);
    g_signal_connect(button, "drag-end", G_CALLBACK(workspace_app_drag_end), window);
    g_signal_connect(button, "destroy", G_CALLBACK(workspace_app_destroyed), window);
    gtk_box_pack_start(GTK_BOX(row), button, FALSE, FALSE, 0);
    gtk_widget_show_all(button);
    return button;
}

static void workspace_app_update(TaskWindow *window, JsonObject *workspace, GHashTable *rows, const char *title) {
    const char *name = workspace ? string_member(workspace, "name") : "";
    gint64 id = workspace ? int_member(workspace, "id", 0) : 0;
    char *selector = NULL;
    GtkWidget *row = NULL;
    if (!g_str_has_prefix(name, "special:") && g_strcmp0(name, "special")) {
        if (id > 0) selector = g_strdup_printf("%" G_GINT64_FORMAT, id);
        if (selector) row = g_hash_table_lookup(rows, selector);
        if (*name && (!selector || !row)) {
            char *named = g_strconcat("name:", name, NULL);
            GtkWidget *named_row = g_hash_table_lookup(rows, named);
            if (named_row || !selector) {
                g_free(selector); selector = named; row = named_row;
            } else g_free(named);
        }
    }
    g_free(window->workspace);
    window->workspace = selector;
    if (window->tile && gtk_widget_get_parent(window->tile) != row)
        gtk_widget_destroy(window->tile);
    if (!row) return;
    if (!window->tile) window->tile = workspace_app_new(window, row);
    GtkWidget *image = gtk_bin_get_child(GTK_BIN(window->tile));
    AtkObject *accessible = gtk_widget_get_accessible(window->tile);
    if (g_strcmp0(atk_object_get_name(accessible), title)) {
        atk_object_set_name(accessible, title);
        char *tip = g_strdup_printf("%s\n%s", title, fusion_gtk_text("Drag to another workspace"));
        gtk_widget_set_tooltip_text(window->tile, tip);
        g_free(tip);
        /* The preview reads the original title from the child. The parent
         * provides the visible tooltip for the whole button. */
        gtk_widget_set_tooltip_text(image, title);
        gtk_widget_set_has_tooltip(image, FALSE);
    }
    GtkStyleContext *style = gtk_widget_get_style_context(window->tile);
    if (!g_strcmp0(window->owner->active, window->address)) gtk_style_context_add_class(style, "active");
    else gtk_style_context_remove_class(style, "active");
    fusion_preview_attach(window->tile, id);
}
