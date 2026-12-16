/* Shared only within one Waybar window; app pins keep their own menu. */
#pragma once
#include "../../language/gtk_translation.h"
#include <gtk/gtk.h>

typedef struct {
    GtkWidget *(*submenu)(gpointer owner);
    gpointer owner;
} XetalBarOptionsMenu;

/* Waybar uses GTK 3; keep its native icon column and accessible menu labels. */
G_GNUC_BEGIN_IGNORE_DEPRECATIONS
static inline void xetal_menu_item_icon(GtkWidget *item, const char *icon) {
    gtk_image_menu_item_set_image(GTK_IMAGE_MENU_ITEM(item), gtk_image_new_from_icon_name(icon, GTK_ICON_SIZE_MENU));
    gtk_image_menu_item_set_always_show_image(GTK_IMAGE_MENU_ITEM(item), TRUE);
}

static inline GtkWidget *xetal_icon_menu_item(const char *label, const char *icon) {
    GtkWidget *item = gtk_image_menu_item_new_with_label(label);
    if (icon) xetal_menu_item_icon(item, icon);
    return item;
}
G_GNUC_END_IGNORE_DEPRECATIONS

#define FUSION_WINDOW_CLOSE_TARGET "fusion-window-close-target"

static inline void xetal_set_window_close_target(GtkWidget *button, const char *helper,
                                                 const char *address, gint64 pid, const char *stable_id) {
    if (pid <= 0 && !*stable_id) return;
    char number[24];
    g_snprintf(number, sizeof number, "%" G_GINT64_FORMAT, pid);
    const char *argv[] = {"python3", helper, address, "--close", number, stable_id, NULL};
    g_object_set_data_full(G_OBJECT(button), FUSION_WINDOW_CLOSE_TARGET,
        g_variant_ref_sink(g_variant_new_strv(argv, -1)), (GDestroyNotify)g_variant_unref);
}

static inline void xetal_close_window(GtkMenuItem *item, gpointer target) {
    const char **argv = g_variant_get_strv(target, NULL);
    GError *error = NULL;
    GSubprocess *child = g_subprocess_newv(argv, G_SUBPROCESS_FLAGS_NONE, &error);
    g_free(argv);
    if (child) g_object_unref(child);
    else { g_warning("Could not close window: %s", error->message); g_error_free(error); }
}

static inline void xetal_append_window_close(GtkWidget *menu, GtkWidget *button) {
    GVariant *target = g_object_get_data(G_OBJECT(button), FUSION_WINDOW_CLOSE_TARGET);
    if (!target) return;
    GtkWidget *item = xetal_icon_menu_item(fusion_gtk_text("Close"), "window-close-symbolic");
    /* A snapshot can remove the button while the popup is still open. */
    g_object_set_data_full(G_OBJECT(item), FUSION_WINDOW_CLOSE_TARGET, g_variant_ref(target),
                           (GDestroyNotify)g_variant_unref);
    g_signal_connect(item, "activate", G_CALLBACK(xetal_close_window), target);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), gtk_separator_menu_item_new());
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), item);
}

static inline void xetal_append_bar_options(GtkWidget *menu, GtkWidget *anchor, gboolean separator) {
    GtkWidget *top = gtk_widget_get_toplevel(anchor);
    XetalBarOptionsMenu *options = g_object_get_data(G_OBJECT(top), "xetal-bar-options");
    if (!options) return;
    if (separator) gtk_menu_shell_append(GTK_MENU_SHELL(menu), gtk_separator_menu_item_new());
    GtkWidget *item = xetal_icon_menu_item(fusion_gtk_text("Options"), "preferences-system");
    gtk_style_context_add_class(gtk_widget_get_style_context(item), "xetal-bar-options-entry");
    gtk_menu_item_set_submenu(GTK_MENU_ITEM(item), options->submenu(options->owner));
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), item);
}
