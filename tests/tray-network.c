/* Render the retained native network shortcut in the real Waybar stylesheet. */
#include <gtk/gtk.h>

static void settle(void) {
    for (int i=0;i<20;i++) {
        while (g_main_context_iteration(NULL,FALSE)) {}
        g_usleep(1000);
    }
}

int main(int argc,char **argv) {
    gtk_init(&argc,&argv);g_assert_cmpint(argc,==,5);GError *error=NULL;
    GtkCssProvider *css=gtk_css_provider_new();
    g_assert_true(gtk_css_provider_load_from_path(css,argv[1],&error));g_assert_no_error(error);
    gtk_style_context_add_provider_for_screen(gdk_screen_get_default(),GTK_STYLE_PROVIDER(css),GTK_STYLE_PROVIDER_PRIORITY_USER);
    GtkWidget *window=gtk_offscreen_window_new();gtk_widget_set_name(window,"waybar");
    GtkWidget *icon=gtk_label_new(argv[2]);gtk_widget_set_name(icon,"custom-network");
    gtk_style_context_add_class(gtk_widget_get_style_context(icon),"online");
    gtk_widget_set_size_request(icon,80,42);gtk_container_add(GTK_CONTAINER(window),icon);
    gtk_widget_show_all(window);settle();
    g_assert_cmpint(pango_layout_get_unknown_glyphs_count(gtk_label_get_layout(GTK_LABEL(icon))),==,0);
    GdkPixbuf *render=gtk_offscreen_window_get_pixbuf(GTK_OFFSCREEN_WINDOW(window));
    g_assert_true(gdk_pixbuf_save(render,argv[3],"png",&error,NULL));g_assert_no_error(error);g_object_unref(render);
    gtk_label_set_text(GTK_LABEL(icon),"");settle();
    render=gtk_offscreen_window_get_pixbuf(GTK_OFFSCREEN_WINDOW(window));
    g_assert_true(gdk_pixbuf_save(render,argv[4],"png",&error,NULL));g_assert_no_error(error);g_object_unref(render);
    gtk_widget_destroy(window);g_object_unref(css);return 0;
}
