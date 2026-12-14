/* Destinations live on the whole workspace pill, including its label, child
 * icons and empty space. Only running windows from this Waybar offer this type. */
#pragma once
#include "window_drag.h"

typedef struct {
    GdkDragContext *context;
    GWeakRef destination;
    guint time;
} WorkspaceMove;

static gboolean workspace_landing_end(gpointer data) {
    GtkWidget *button = data;
    g_object_set_data(G_OBJECT(button), "fusion-landing-timer", NULL);
    gtk_style_context_remove_class(gtk_widget_get_style_context(button), "workspace-drop-landed");
    return G_SOURCE_REMOVE;
}

static void workspace_move_done(GObject *process, GAsyncResult *result, gpointer data) {
    WorkspaceMove *move = data;
    gboolean moved = g_subprocess_wait_check_finish(G_SUBPROCESS(process), result, NULL);
    GtkWidget *button = g_weak_ref_get(&move->destination);
    if (button && moved && g_object_get_data(G_OBJECT(button), "fusion-workspace-selector")) {
        guint previous = GPOINTER_TO_UINT(g_object_get_data(G_OBJECT(button), "fusion-landing-timer"));
        if (previous) g_source_remove(previous);
        gtk_style_context_add_class(gtk_widget_get_style_context(button), "workspace-drop-landed");
        guint timer = g_timeout_add_full(G_PRIORITY_DEFAULT, 420, workspace_landing_end,
                                         g_object_ref(button), g_object_unref);
        g_object_set_data(G_OBJECT(button), "fusion-landing-timer", GUINT_TO_POINTER(timer));
    }
    gtk_drag_finish(move->context, moved, FALSE, move->time);
    g_clear_object(&button);
    g_weak_ref_clear(&move->destination);
    g_object_unref(move->context);
    g_free(move);
}

static GVariant *workspace_source(GtkWidget *button, GdkDragContext *context) {
    GtkWidget *source = gtk_drag_get_source_widget(context);
    GVariant *window = source ? g_object_get_data(G_OBJECT(source), FUSION_WINDOW_DRAG) : NULL;
    const char *target = g_object_get_data(G_OBJECT(button), "fusion-workspace-selector");
    if (!window || !target || !gtk_widget_is_visible(button) ||
        gtk_drag_dest_find_target(button, context, NULL) == GDK_NONE) return NULL;
    const char *origin;
    g_variant_get_child(window, 2, "&s", &origin);
    return strcmp(origin, target) ? window : NULL;
}

static gboolean workspace_drag_motion(GtkWidget *button, GdkDragContext *context, int x, int y,
                                      guint time, gpointer data) {
    gboolean allowed = workspace_source(button, context) != NULL;
    GtkStyleContext *style = gtk_widget_get_style_context(button);
    if (allowed) gtk_style_context_add_class(style, "workspace-drop-hover");
    else gtk_style_context_remove_class(style, "workspace-drop-hover");
    gdk_drag_status(context, allowed ? GDK_ACTION_MOVE : 0, time);
    return allowed;
}

static void workspace_drag_leave(GtkWidget *button, GdkDragContext *context, guint time, gpointer data) {
    gtk_style_context_remove_class(gtk_widget_get_style_context(button), "workspace-drop-hover");
}

static gboolean workspace_drop(GtkWidget *button, GdkDragContext *context, int x, int y,
                               guint time, gpointer data) {
    GVariant *window = workspace_source(button, context);
    workspace_drag_leave(button, context, time, NULL);
    if (!window) return FALSE;
    const char *address, *origin, *helper;
    gint64 pid;
    g_variant_get(window, "(&sx&s&s)", &address, &pid, &origin, &helper);
    const char *target = g_object_get_data(G_OBJECT(button), "fusion-workspace-selector");
    char *pid_text = g_strdup_printf("%" G_GINT64_FORMAT, pid);
    GSubprocess *process = g_subprocess_new(G_SUBPROCESS_FLAGS_STDOUT_SILENCE, NULL,
        "python3", helper, address, "--move", pid_text, origin, target, NULL);
    g_free(pid_text);
    if (!process) {
        gtk_drag_finish(context, FALSE, FALSE, time);
        return TRUE;
    }
    WorkspaceMove *move = g_new0(WorkspaceMove, 1);
    move->context = g_object_ref(context);
    move->time = time;
    g_weak_ref_init(&move->destination, button);
    g_subprocess_wait_check_async(process, NULL, workspace_move_done, move);
    g_object_unref(process);
    return TRUE;
}

static void workspace_drop_attach(Decoration *d, long number) {
    char *name = g_strdup(d->original_label);
    g_strstrip(name);
    char *selector = number > 0 ? g_strdup_printf("%ld", number) :
        (*name ? g_strconcat("name:", name, NULL) : NULL);
    g_free(name);
    if (!selector) return;
    d->apps = gtk_box_new(gtk_orientable_get_orientation(GTK_ORIENTABLE(d->content)), 3);
    gtk_box_pack_start(GTK_BOX(d->row), d->apps, FALSE, FALSE, 0);
    /* A centered native label means the user's workspace taskbar is off. */
    if (!gtk_box_get_center_widget(GTK_BOX(d->content)))
        g_object_set_data(G_OBJECT(d->button), "fusion-workspace-apps", d->apps);
    g_object_set_data_full(G_OBJECT(d->button), "fusion-workspace-selector", selector, g_free);
    GtkTargetEntry target = {FUSION_WINDOW_DRAG, GTK_TARGET_SAME_APP, 0};
    gtk_drag_dest_set(d->button, 0, &target, 1, GDK_ACTION_MOVE);
    g_signal_connect(d->button, "drag-motion", G_CALLBACK(workspace_drag_motion), d);
    g_signal_connect(d->button, "drag-leave", G_CALLBACK(workspace_drag_leave), d);
    g_signal_connect(d->button, "drag-drop", G_CALLBACK(workspace_drop), d);
}

static void workspace_drop_detach(Decoration *d) {
    gtk_drag_dest_unset(d->button);
    g_signal_handlers_disconnect_by_data(d->button, d);
    guint timer = GPOINTER_TO_UINT(g_object_get_data(G_OBJECT(d->button), "fusion-landing-timer"));
    if (timer) g_source_remove(timer);
    workspace_landing_end(d->button);
    gtk_style_context_remove_class(gtk_widget_get_style_context(d->button), "workspace-drop-hover");
    g_object_set_data(G_OBJECT(d->button), "fusion-workspace-selector", NULL);
    g_object_set_data(G_OBJECT(d->button), "fusion-workspace-apps", NULL);
}
