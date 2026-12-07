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
