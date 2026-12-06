/* Read-only observations of actual Waybar buttons and GTK popups in tests. */
#include "../config/hypr/waybar/pins/waybar_cffi_module.h"
#include <gtk-layer-shell.h>
#include <json-glib/json-glib.h>
#include <string.h>
const size_t wbcffi_version=2;
typedef struct {GtkWidget *root;guint timer;} Observer;
static void text(JsonBuilder *b,const char *key,const char *value) {
    json_builder_set_member_name(b,key);json_builder_add_string_value(b,value?value:"");
}
static void number(JsonBuilder *b,const char *key,int value) {
    json_builder_set_member_name(b,key);json_builder_add_int_value(b,value);
}
static GtkWidget *find_image(GtkWidget *widget) {
    if(GTK_IS_IMAGE(widget))return widget;
    if(!GTK_IS_CONTAINER(widget))return NULL;
    GtkWidget *found=NULL;GList *children=gtk_container_get_children(GTK_CONTAINER(widget));
    for(GList *it=children;it && !found;it=it->next)found=find_image(it->data);
    g_list_free(children);return found;
}
static void walk(GtkWidget *widget,GtkWidget *top,JsonBuilder *b,gboolean menus) {
    if(!gtk_widget_get_mapped(widget))return;
    GtkStyleContext *style=gtk_widget_get_style_context(widget);
    const char *name=gtk_widget_get_name(widget);
    if(menus && GTK_IS_MENU(widget)) {
        json_builder_begin_object(b);json_builder_set_member_name(b,"items");json_builder_begin_array(b);
        GList *children=gtk_container_get_children(GTK_CONTAINER(widget));
        for(GList *it=children;it;it=it->next) if(GTK_IS_MENU_ITEM(it->data)) {
            const char *label=gtk_menu_item_get_label(it->data);
            if(label) json_builder_add_string_value(b,label);
        }
        g_list_free(children);json_builder_end_array(b);json_builder_end_object(b);return;
    }
    if(!menus && (gtk_style_context_has_class(style,"running-task") || gtk_style_context_has_class(style,"pin")
                 || !strcmp(name,"workspace-mode") || !strcmp(name,"custom-launcher") || !strcmp(name,"custom-updates"))) {
        int x=0,y=0;gtk_widget_translate_coordinates(widget,top,0,0,&x,&y);
        json_builder_begin_object(b);text(b,"kind",gtk_style_context_has_class(style,"running-task")?"task":
            gtk_style_context_has_class(style,"pin")?"pin":name);text(b,"name",name);
        number(b,"x",x);number(b,"y",y);number(b,"width",gtk_widget_get_allocated_width(widget));
        number(b,"height",gtk_widget_get_allocated_height(widget));
        text(b,"address",g_object_get_data(G_OBJECT(widget),"fusion-preview-address"));
        GtkWidget *image=find_image(widget);
        if(image && gtk_image_get_storage_type(GTK_IMAGE(image))==GTK_IMAGE_GICON) {
            GIcon *icon=NULL;gtk_image_get_gicon(GTK_IMAGE(image),&icon,NULL);char *value=g_icon_to_string(icon);
            text(b,"icon",value);g_free(value);number(b,"icon_size",gtk_image_get_pixel_size(GTK_IMAGE(image)));
        }
        json_builder_end_object(b);return;
    }
    if(GTK_IS_CONTAINER(widget)) {
        GList *children=gtk_container_get_children(GTK_CONTAINER(widget));
        for(GList *it=children;it;it=it->next)walk(it->data,top,b,menus);
        g_list_free(children);
    }
}
static gboolean observe(gpointer data) {
    Observer *o=data;GtkWidget *top=gtk_widget_get_toplevel(o->root);
    if(!GTK_IS_WINDOW(top))return G_SOURCE_CONTINUE;
    GdkMonitor *monitor=gtk_layer_get_monitor(GTK_WINDOW(top));if(!monitor)return G_SOURCE_CONTINUE;
    GdkRectangle area;gdk_monitor_get_geometry(monitor,&area);
    JsonBuilder *b=json_builder_new();json_builder_begin_object(b);
    number(b,"x",area.x);json_builder_set_member_name(b,"buttons");json_builder_begin_array(b);
    walk(top,top,b,FALSE);json_builder_end_array(b);
    json_builder_set_member_name(b,"menus");json_builder_begin_array(b);
    GList *tops=gtk_window_list_toplevels();for(GList *it=tops;it;it=it->next)walk(it->data,it->data,b,TRUE);
    g_list_free(tops);json_builder_end_array(b);json_builder_end_object(b);
    JsonNode *node=json_builder_get_root(b);JsonGenerator *g=json_generator_new();json_generator_set_root(g,node);
    char *value=json_generator_to_data(g,NULL),*path=g_strdup_printf("%s/observe-%d.json",g_getenv("FUSION_MENU_REPORT"),area.x);
    g_file_set_contents(path,value,-1,NULL);g_free(path);g_free(value);json_node_free(node);g_object_unref(g);g_object_unref(b);
    return G_SOURCE_CONTINUE;
}
void *wbcffi_init(const wbcffi_init_info *info,const wbcffi_config_entry *entries,size_t length) {
    Observer *o=g_new0(Observer,1);o->root=gtk_label_new("");gtk_container_add(info->get_root_widget(info->obj),o->root);
    gtk_widget_show(o->root);o->timer=g_timeout_add(80,observe,o);return o;
}
void wbcffi_deinit(void *instance) {Observer *o=instance;g_source_remove(o->timer);gtk_widget_destroy(o->root);g_free(o);}
void wbcffi_update(void *instance) {}
void wbcffi_refresh(void *instance,int signal) {}
