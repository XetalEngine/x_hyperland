/* Native GTK harness: drives the actual module inside a disposable Xvfb. */
#include "pins.c"
#include <glib-unix.h>
static GtkWidget *host;
static GtkContainer *get_root(wbcffi_module *module) { return GTK_CONTAINER(host); }
static gboolean stop(gpointer data) { gtk_main_quit(); return G_SOURCE_REMOVE; }
static gboolean capture_drop(gpointer data) {
    Pins *pins=data;GList *children=gtk_container_get_children(GTK_CONTAINER(pins->box));
    for(GList *it=children;it;it=it->next) {
        GtkWidget *button=it->data;GtkStyleContext *style=gtk_widget_get_style_context(button);
        gboolean before=gtk_style_context_has_class(style,"drop-before");
        if(!before && !gtk_style_context_has_class(style,"drop-after"))continue;
        int width=gtk_widget_get_allocated_width(button),height=gtk_widget_get_allocated_height(button);
        cairo_surface_t *surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,width,height);
        cairo_t *cr=cairo_create(surface);gtk_widget_draw(button,cr);cairo_destroy(cr);
        char *directory=g_path_get_dirname(pins->helper),*path=g_build_filename(directory,"drop-line.png",NULL);
        cairo_surface_write_to_png(surface,path);cairo_surface_destroy(surface);g_free(path);
        path=g_build_filename(directory,"drop-side",NULL);g_file_set_contents(path,before?"before":"after",-1,NULL);
        g_free(path);g_free(directory);break;
    }
    g_list_free(children);return G_SOURCE_CONTINUE;
}
int main(int argc, char **argv) {
    gtk_init(&argc, &argv);
    if (argc != 2) return 2;
    GtkWidget *window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(window), "Xetal pin widget test");
    gtk_window_set_default_size(GTK_WINDOW(window), 320, 60);
    host = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    gtk_container_add(GTK_CONTAINER(window), host);
    GtkCssProvider *css = gtk_css_provider_new();
    gtk_css_provider_load_from_data(css, "#xetal-pins .pin { min-width: 36px; padding: 4px; border: 2px solid transparent; }"
        "#xetal-pins .pin.drop-before {border-left-color:#ff7d22;} #xetal-pins .pin.drop-after {border-right-color:#ff7d22;}", -1, NULL);
    g_object_set(gtk_settings_get_default(),"gtk-enable-animations",FALSE,NULL);
    gtk_style_context_add_provider_for_screen(gdk_screen_get_default(), GTK_STYLE_PROVIDER(css), GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
    gchar *quoted = g_strdup_printf("\"%s\"", argv[1]);
    wbcffi_config_entry entry = {"helper", quoted};
    wbcffi_init_info info = {.get_root_widget = get_root};
    Pins *instance = wbcffi_init(&info, &entry, 1);
    g_free(quoted);
    gtk_widget_show_all(window);
    guint capture=g_timeout_add(100,capture_drop,instance);
    g_unix_signal_add(SIGTERM, stop, NULL);
    gtk_main();
    g_source_remove(capture);
    wbcffi_deinit(instance);
    gtk_widget_destroy(window);
    g_object_unref(css);
    return 0;
}
