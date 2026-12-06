/* One icon renderer for pinned launchers and running windows. GtkImage tracks
 * the current screen's theme, including live icon-theme changes and scaling. */
#pragma once
#include <gtk/gtk.h>

#define FUSION_APP_ICON_SIZE 21

static inline GIcon *fusion_app_icon(const char *name) {
    if (name && g_path_is_absolute(name) && g_file_test(name, G_FILE_TEST_IS_REGULAR)) {
        GFile *file = g_file_new_for_path(name);
        GIcon *icon = g_file_icon_new(file);
        g_object_unref(file); return icon;
    }
    return g_themed_icon_new(name && *name && !g_path_is_absolute(name) ? name : "application-x-executable");
}

static inline void fusion_app_image(GtkWidget *image, GIcon *icon) {
    gtk_image_set_pixel_size(GTK_IMAGE(image), FUSION_APP_ICON_SIZE);
    gtk_image_set_from_gicon(GTK_IMAGE(image), icon, GTK_ICON_SIZE_MENU);
}
