/* Move the existing GTK buttons with the frame clock. Input regions follow
 * their painted positions; final allocations remain available for drag hit
 * testing so a sliding neighbor cannot make the insertion point oscillate. */
#pragma once

static gboolean task_motion_enabled(Taskbar *bar) {
    gboolean enabled=TRUE;
    g_object_get(gtk_widget_get_settings(bar->root),"gtk-enable-animations",&enabled,NULL);
    return enabled;
}
static double task_motion_progress(Taskbar *bar) {
    if(!bar->motion_tick || !task_motion_enabled(bar))return 1;
    double t=CLAMP((g_get_monotonic_time()-bar->motion_started)/220000.,0.,1.);
    return 1-(1-t)*(1-t)*(1-t);
}
static void task_motion_sample(Taskbar *bar) {
    double p=task_motion_progress(bar);
    GHashTableIter iter;gpointer value;g_hash_table_iter_init(&iter,bar->windows);
    while(g_hash_table_iter_next(&iter,NULL,&value)) {
        TaskWindow *window=value;
        window->motion_x=window->motion_from+(window->motion_target.x-window->motion_from)*p;
    }
}
static void task_motion_place(Taskbar *bar) {
    GtkAllocation box;gtk_widget_get_allocation(bar->box,&box);
    GHashTableIter iter;gpointer value;g_hash_table_iter_init(&iter,bar->windows);
    while(g_hash_table_iter_next(&iter,NULL,&value)) {
        TaskWindow *window=value;if(!window->motion_ready)continue;
        GtkAllocation area=window->motion_target;
        area.x=box.x+(int)round(window->motion_x);area.y+=box.y;
        gtk_widget_size_allocate(window->button,&area);
    }
    gtk_widget_queue_draw(bar->box);
}
static gboolean task_motion_frame(GtkWidget *widget,GdkFrameClock *clock,gpointer data) {
    Taskbar *bar=data;task_motion_sample(bar);task_motion_place(bar);
    if(task_motion_progress(bar)<1)return G_SOURCE_CONTINUE;
    bar->motion_tick=0;publish_targets(bar);return G_SOURCE_REMOVE;
}
static void task_motion_allocated(GtkWidget *box,GtkAllocation *allocation,gpointer data) {
    Taskbar *bar=data;if(bar->motion_allocating)return;
    bar->motion_allocating=TRUE;task_motion_sample(bar);
    gboolean changed=FALSE;
    GHashTableIter iter;gpointer value;g_hash_table_iter_init(&iter,bar->windows);
    while(g_hash_table_iter_next(&iter,NULL,&value)) {
        TaskWindow *window=value;GtkAllocation target;gtk_widget_get_allocation(window->button,&target);
        target.x-=allocation->x;target.y-=allocation->y;
        if(!window->motion_ready)window->motion_x=window->motion_from=target.x;
        else if(window->motion_target.x!=target.x)changed=TRUE;
        window->motion_target=target;window->motion_ready=TRUE;
    }
    if(changed) {
        g_hash_table_iter_init(&iter,bar->windows);
        while(g_hash_table_iter_next(&iter,NULL,&value)) {
            TaskWindow *window=value;window->motion_from=window->motion_x;
        }
        bar->motion_started=g_get_monotonic_time();
        if(!bar->motion_tick && task_motion_enabled(bar))
            bar->motion_tick=gtk_widget_add_tick_callback(box,task_motion_frame,bar,NULL);
    }
    task_motion_sample(bar);task_motion_place(bar);
    bar->motion_pending=FALSE;bar->motion_allocating=FALSE;
}
static void task_drag_round_rect(cairo_t *cr,double x,double y,double width,double height,double radius) {
    radius=MIN(radius,MIN(width,height)/2);
    cairo_new_sub_path(cr);cairo_arc(cr,x+width-radius,y+radius,radius,-G_PI/2,0);
    cairo_arc(cr,x+width-radius,y+height-radius,radius,0,G_PI/2);
    cairo_arc(cr,x+radius,y+height-radius,radius,G_PI/2,G_PI);
    cairo_arc(cr,x+radius,y+radius,radius,G_PI,3*G_PI/2);cairo_close_path(cr);
}
static void task_drag_tile(TaskWindow *window,GdkDragContext *context) {
    GtkWidget *widget=window->button;Taskbar *bar=window->owner;
    int width=gtk_widget_get_allocated_width(widget),height=gtk_widget_get_allocated_height(widget);
    GtkAllocation allocation;gtk_widget_get_allocation(widget,&allocation);
    gtk_widget_size_allocate(widget,&allocation);
    int scale=gtk_widget_get_scale_factor(widget),padding=9;
    double lift=task_motion_enabled(bar)?1.025:1.;
    int sw=(int)ceil(width*lift)+padding*2,sh=(int)ceil(height*lift)+padding*2;
    cairo_surface_t *surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,sw*scale,sh*scale);
    cairo_surface_set_device_scale(surface,scale,scale);cairo_t *cr=cairo_create(surface);
    for(int blur=7;blur>0;--blur) {
        task_drag_round_rect(cr,padding-blur/2.,padding+2-blur/2.,width*lift+blur,height*lift+blur,7+blur/2.);
        cairo_set_source_rgba(cr,0,0,0,.025);cairo_fill(cr);
    }
    cairo_translate(cr,padding,padding-1);cairo_scale(cr,lift,lift);
    task_drag_round_rect(cr,0,0,width,height,6);cairo_clip(cr);
    /* Reuse the bar's actual background, including light themes and textures. */
    GtkStyleContext *background=gtk_widget_get_style_context(gtk_widget_get_toplevel(widget));
    gtk_render_background(background,cr,0,0,width,height);
    GdkRGBA accent=bar->settings.accent;accent.alpha=.14;
    gdk_cairo_set_source_rgba(cr,&accent);cairo_paint(cr);
    gtk_widget_draw(widget,cr);cairo_reset_clip(cr);
    task_drag_round_rect(cr,.5,.5,width-1,height-1,6);
    accent.alpha=.85;gdk_cairo_set_source_rgba(cr,&accent);cairo_set_line_width(cr,1);cairo_stroke(cr);
    cairo_destroy(cr);
    cairo_surface_set_device_offset(surface,-(padding+CLAMP(window->press_x,0,width)*lift)*scale,
                                   -(padding+CLAMP(window->press_y,0,height)*lift)*scale);
    gtk_drag_set_icon_surface(context,surface);cairo_surface_destroy(surface);
}
