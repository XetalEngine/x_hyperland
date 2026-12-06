/* Real GTK drag/drop harness, with disposable windows and activation logs. */
#include "taskbar.c"
#include <glib-unix.h>
static GtkWidget *host,*top;
static Taskbar *bar;
static JsonParser *parser;
static JsonArray *clients;
static char *directory,*helper,*activate_path;
static GtkContainer *root(wbcffi_module *unused){return GTK_CONTAINER(host);}
static void start_bar(void) {
    wbcffi_init_info info={.get_root_widget=root};
    char *h=g_strdup_printf("\"%s\"",helper),*a=g_strdup_printf("\"%s\"",activate_path);
    wbcffi_config_entry config[]={{"helper",h},{"activate",a}};
    bar=wbcffi_init(&info,config,2);g_free(h);g_free(a);
    bar->target_dir=g_strdup(directory);bar->monitor=0;
    reconcile(bar,clients,0);bar->ready=TRUE;update_visibility(bar);
    gtk_widget_show_all(top);
}
static gboolean stop(gpointer data){gtk_main_quit();return G_SOURCE_REMOVE;}
static void command(void) {
    char *path=g_build_filename(directory,"command",NULL),*text=NULL;
    if(!g_file_get_contents(path,&text,NULL,NULL)){g_free(path);return;}
    g_unlink(path);g_free(path);g_strstrip(text);
    JsonObject *first=json_array_get_object_element(clients,0);
    if(!strcmp(text,"restart")){wbcffi_deinit(bar);start_bar();}
    else if(!strcmp(text,"minimize"))json_object_set_string_member(json_object_get_object_member(first,"workspace"),"name","special:xetal-minimized-ws-1");
    else if(!strcmp(text,"restore"))json_object_set_string_member(json_object_get_object_member(first,"workspace"),"name","1");
    else if(!strcmp(text,"focus")){g_free(bar->active);bar->active=g_strdup("0x20");}
    else if(!strcmp(text,"rename"))json_object_set_string_member(json_array_get_object_element(clients,1),"title","Another title");
    else if(!strcmp(text,"close"))json_object_set_boolean_member(json_array_get_object_element(clients,2),"mapped",FALSE);
    else if(!strcmp(text,"close-source"))json_object_set_boolean_member(first,"mapped",FALSE);
    else if(!strcmp(text,"reuse"))json_object_set_int_member(first,"pid",11);
    else if(!strcmp(text,"new"))json_object_set_boolean_member(json_array_get_object_element(clients,3),"mapped",TRUE);
    else if(!strcmp(text,"icons")){bar->settings.text=FALSE;bar->settings.checked=g_get_monotonic_time()+G_USEC_PER_SEC*60;}
    else if(!strcmp(text,"wide"))gtk_window_resize(GTK_WINDOW(top),1200,80);
    else if(!strcmp(text,"narrow"))gtk_window_resize(GTK_WINDOW(top),130,80);
    else if(!strcmp(text,"motion-off"))g_object_set(gtk_settings_get_default(),"gtk-enable-animations",FALSE,NULL);
    else if(!strcmp(text,"motion-on"))g_object_set(gtk_settings_get_default(),"gtk-enable-animations",TRUE,NULL);
    g_free(text);
}
static gboolean report(gpointer unused) {
    command();reconcile(bar,clients,0);update_visibility(bar);
    JsonBuilder *builder=json_builder_new();json_builder_begin_object(builder);
    json_builder_set_member_name(builder,"dragging");json_builder_add_boolean_value(builder,bar->drag_context!=NULL);
    json_builder_set_member_name(builder,"animating");json_builder_add_boolean_value(builder,bar->motion_tick!=0);
    json_builder_set_member_name(builder,"committed");json_builder_add_boolean_value(builder,bar->drag_committed);
    json_builder_set_member_name(builder,"pending");json_builder_add_boolean_value(builder,bar->motion_pending);
    json_builder_set_member_name(builder,"width");json_builder_add_int_value(builder,gtk_widget_get_allocated_width(bar->root));
    json_builder_set_member_name(builder,"drag_x");json_builder_add_int_value(builder,bar->drag_x);
    json_builder_set_member_name(builder,"upper");json_builder_add_double_value(builder,gtk_adjustment_get_upper(gtk_scrolled_window_get_hadjustment(GTK_SCROLLED_WINDOW(bar->root))));
    json_builder_set_member_name(builder,"scroll");json_builder_add_double_value(builder,gtk_adjustment_get_value(gtk_scrolled_window_get_hadjustment(GTK_SCROLLED_WINDOW(bar->root))));
    json_builder_set_member_name(builder,"buttons");json_builder_begin_array(builder);
    GList *children=gtk_container_get_children(GTK_CONTAINER(bar->box));
    for(GList *it=children;it;it=it->next) {
        GtkWidget *button=it->data;TaskWindow *window=g_object_get_data(G_OBJECT(button),"fusion-task-window");
        int x=0,y=0;gtk_widget_translate_coordinates(button,top,0,0,&x,&y);
        json_builder_begin_object(builder);
        json_builder_set_member_name(builder,"address");json_builder_add_string_value(builder,window->address);
        json_builder_set_member_name(builder,"x");json_builder_add_int_value(builder,x);
        json_builder_set_member_name(builder,"y");json_builder_add_int_value(builder,y);
        json_builder_set_member_name(builder,"width");json_builder_add_int_value(builder,gtk_widget_get_allocated_width(button));
        json_builder_set_member_name(builder,"height");json_builder_add_int_value(builder,gtk_widget_get_allocated_height(button));
        int ex=0,ey=0;GdkWindow *event_window=gtk_button_get_event_window(GTK_BUTTON(button));
        if(event_window)gdk_window_get_origin(event_window,&ex,&ey);
        json_builder_set_member_name(builder,"event_x");json_builder_add_int_value(builder,ex);
        json_builder_set_member_name(builder,"event_y");json_builder_add_int_value(builder,ey);
        json_builder_end_object(builder);
    }
    g_list_free(children);json_builder_end_array(builder);json_builder_end_object(builder);
    JsonNode *node=json_builder_get_root(builder);JsonGenerator *generator=json_generator_new();json_generator_set_root(generator,node);
    char *contents=json_generator_to_data(generator,NULL),*path=g_build_filename(directory,"report.json",NULL);
    g_file_set_contents_full(path,contents,-1,G_FILE_SET_CONTENTS_CONSISTENT,0600,NULL);
    g_free(path);g_free(contents);json_node_free(node);g_object_unref(generator);g_object_unref(builder);
    return G_SOURCE_CONTINUE;
}
static gboolean capture_line(GtkWidget *widget,cairo_t *unused,gpointer data) {
    /* Capture after GTK has allocated/painted this frame, not between layout
     * invalidation and allocation when an animated preview is being moved. */
    if(bar->drop_button) {
        GtkWidget *button=bar->drop_button;int width=gtk_widget_get_allocated_width(button),height=gtk_widget_get_allocated_height(button);
        cairo_surface_t *surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,width,height);
        cairo_t *cr=cairo_create(surface);gtk_widget_draw(button,cr);cairo_destroy(cr);
        char *path=g_build_filename(directory,"line.png",NULL);cairo_surface_write_to_png(surface,path);g_free(path);cairo_surface_destroy(surface);
        path=g_build_filename(directory,"line-side",NULL);g_file_set_contents(path,bar->drop_after?"after":"before",-1,NULL);g_free(path);
    }
    return FALSE;
}
int main(int argc,char **argv) {
    gtk_init(&argc,&argv);g_assert_cmpint(argc,==,2);g_unsetenv("HYPRLAND_INSTANCE_SIGNATURE");directory=argv[1];
    helper=g_build_filename(directory,"helper.py",NULL);activate_path=g_build_filename(directory,"activate.py",NULL);
    char *settings=g_build_filename(directory,"minimize.conf",NULL),*colors=g_build_filename(directory,"current.colors",NULL);
    g_setenv("XETAL_MINIMIZE_CONFIG",settings,TRUE);g_setenv("XETAL_MINIMIZE_COLORS",colors,TRUE);g_free(settings);g_free(colors);
    g_object_set(gtk_settings_get_default(),"gtk-enable-animations",TRUE,NULL);
    top=gtk_window_new(GTK_WINDOW_TOPLEVEL);gtk_window_set_title(GTK_WINDOW(top),"Fusion task reorder test");
    gtk_window_set_default_size(GTK_WINDOW(top),800,80);host=gtk_box_new(GTK_ORIENTATION_HORIZONTAL,0);gtk_container_add(GTK_CONTAINER(top),host);
    g_signal_connect_after(host,"draw",G_CALLBACK(capture_line),NULL);
    parser=json_parser_new();g_assert_true(json_parser_load_from_data(parser,
      "[{\"address\":\"0x10\",\"pid\":1,\"mapped\":true,\"monitor\":0,\"class\":\"kitty\",\"title\":\"Window A\",\"workspace\":{\"name\":\"1\"}},"
      "{\"address\":\"0x20\",\"pid\":2,\"mapped\":true,\"monitor\":0,\"class\":\"kitty\",\"title\":\"Window B\"},"
      "{\"address\":\"0x30\",\"pid\":3,\"mapped\":true,\"monitor\":0,\"class\":\"kitty\",\"title\":\"Window C\"},"
      "{\"address\":\"0x40\",\"pid\":4,\"mapped\":false,\"monitor\":0,\"class\":\"kitty\",\"title\":\"Window D\"}]",-1,NULL));
    clients=json_node_get_array(json_parser_get_root(parser));start_bar();
    guint timer=g_timeout_add(50,report,NULL);g_unix_signal_add(SIGTERM,stop,NULL);gtk_main();
    g_source_remove(timer);wbcffi_deinit(bar);gtk_widget_destroy(top);g_object_unref(parser);g_free(helper);g_free(activate_path);return 0;
}
