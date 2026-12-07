/* Shared GTK frame-clock motion for pinned launchers and running windows.
 * Keep final GtkBox slots separate from the animated allocations used by
 * painting and input. Hit testing a sliding button would move the slot again. */
#pragma once
#include <gtk/gtk.h>
#include <math.h>

typedef struct {
    GtkAllocation target;
    double from, x;
    gboolean ready;
} StripSlot;

typedef struct {
    GtkWidget *box;
    guint tick;
    gint64 started;
    gboolean allocating, pending;
    void (*settled)(gpointer);
    gpointer data;
} StripMotion;

static inline StripSlot *strip_slot(GtkWidget *button) {
    StripSlot *slot = g_object_get_data(G_OBJECT(button), "fusion-strip-slot");
    if (!slot) {
        slot = g_new0(StripSlot, 1);
        g_object_set_data_full(G_OBJECT(button), "fusion-strip-slot", slot, g_free);
    }
    return slot;
}

static inline gboolean strip_animations_enabled(GtkWidget *widget) {
    gboolean enabled = TRUE;
    g_object_get(gtk_widget_get_settings(widget), "gtk-enable-animations", &enabled, NULL);
    return enabled;
}

static inline double strip_progress(StripMotion *motion) {
    if (!motion->tick || !strip_animations_enabled(motion->box)) return 1;
    double t = CLAMP((g_get_monotonic_time() - motion->started) / 220000.0, 0., 1.);
    return 1 - (1-t)*(1-t)*(1-t);
}

static inline void strip_sample(GList *children, double progress) {
    for (GList *it = children; it; it = it->next) {
        StripSlot *slot = strip_slot(it->data);
        slot->x = slot->from + (slot->target.x - slot->from) * progress;
    }
}

static inline void strip_place(StripMotion *motion, GList *children) {
    GtkAllocation box;
    gtk_widget_get_allocation(motion->box, &box);
    for (GList *it = children; it; it = it->next) {
        StripSlot *slot = strip_slot(it->data);
        if (!slot->ready) continue;
        GtkAllocation area = slot->target;
        area.x = box.x + (int)round(slot->x);
        area.y += box.y;
        gtk_widget_size_allocate(it->data, &area);
    }
    gtk_widget_queue_draw(motion->box);
}

static inline gboolean strip_frame(GtkWidget *box, GdkFrameClock *clock, gpointer data) {
    StripMotion *motion = data;
    GList *children = gtk_container_get_children(GTK_CONTAINER(box));
    double progress = strip_progress(motion);
    strip_sample(children, progress);
    strip_place(motion, children);
    g_list_free(children);
    if (progress < 1) return G_SOURCE_CONTINUE;
    motion->tick = 0;
    if (motion->settled) motion->settled(motion->data);
    return G_SOURCE_REMOVE;
}

static inline void strip_allocated(GtkWidget *box, GtkAllocation *allocation, gpointer data) {
    StripMotion *motion = data;
    if (motion->allocating) return;
    motion->allocating = TRUE;
    GList *children = gtk_container_get_children(GTK_CONTAINER(box));
    strip_sample(children, strip_progress(motion));
    gboolean changed = FALSE;
    for (GList *it = children; it; it = it->next) {
        StripSlot *slot = strip_slot(it->data);
        GtkAllocation target;
        gtk_widget_get_allocation(it->data, &target);
        target.x -= allocation->x;
        target.y -= allocation->y;
        if (!slot->ready) slot->x = slot->from = target.x;
        else if (slot->target.x != target.x) changed = TRUE;
        slot->target = target;
        slot->ready = TRUE;
    }
    if (changed) {
        for (GList *it = children; it; it = it->next) {
            StripSlot *slot = strip_slot(it->data);
            slot->from = slot->x;
        }
        motion->started = g_get_monotonic_time();
        if (!motion->tick && gtk_widget_get_mapped(box) && strip_animations_enabled(box))
            motion->tick = gtk_widget_add_tick_callback(box, strip_frame, motion, NULL);
    }
    strip_sample(children, strip_progress(motion));
    strip_place(motion, children);
    g_list_free(children);
    motion->pending = FALSE;
    motion->allocating = FALSE;
}

static inline void strip_motion_init(StripMotion *motion, GtkWidget *box,
                                     void (*settled)(gpointer), gpointer data) {
    motion->box = box;
    motion->settled = settled;
    motion->data = data;
    g_signal_connect_after(box, "size-allocate", G_CALLBACK(strip_allocated), motion);
}

static inline void strip_motion_stop(StripMotion *motion) {
    g_signal_handlers_disconnect_by_func(motion->box, G_CALLBACK(strip_allocated), motion);
    if (motion->tick) gtk_widget_remove_tick_callback(motion->box, motion->tick);
    motion->tick = 0;
}

static inline void strip_round_rect(cairo_t *cr,double x,double y,double width,double height,double radius) {
    radius=MIN(radius,MIN(width,height)/2);
    cairo_new_sub_path(cr);cairo_arc(cr,x+width-radius,y+radius,radius,-G_PI/2,0);
    cairo_arc(cr,x+width-radius,y+height-radius,radius,0,G_PI/2);
    cairo_arc(cr,x+radius,y+height-radius,radius,G_PI/2,G_PI);
    cairo_arc(cr,x+radius,y+radius,radius,G_PI,3*G_PI/2);cairo_close_path(cr);
}
static inline void strip_drag_tile(GtkWidget *widget, GdkDragContext *context,
                                   double press_x, double press_y, GdkRGBA accent) {
    int width=gtk_widget_get_allocated_width(widget),height=gtk_widget_get_allocated_height(widget);
    GtkAllocation allocation;gtk_widget_get_allocation(widget,&allocation);
    gtk_widget_size_allocate(widget,&allocation);
    int scale=gtk_widget_get_scale_factor(widget),padding=9;
    double lift=strip_animations_enabled(widget)?1.025:1.;
    int sw=(int)ceil(width*lift)+padding*2,sh=(int)ceil(height*lift)+padding*2;
    cairo_surface_t *surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,sw*scale,sh*scale);
    cairo_surface_set_device_scale(surface,scale,scale);cairo_t *cr=cairo_create(surface);
    for(int blur=7;blur>0;--blur) {
        strip_round_rect(cr,padding-blur/2.,padding+2-blur/2.,width*lift+blur,height*lift+blur,7+blur/2.);
        cairo_set_source_rgba(cr,0,0,0,.025);cairo_fill(cr);
    }
    cairo_translate(cr,padding,padding-1);cairo_scale(cr,lift,lift);
    strip_round_rect(cr,0,0,width,height,6);cairo_clip(cr);
    /* Reuse the bar's actual background, including light themes and textures. */
    GtkStyleContext *background=gtk_widget_get_style_context(gtk_widget_get_toplevel(widget));
    gtk_render_background(background,cr,0,0,width,height);
    accent.alpha=.14;
    gdk_cairo_set_source_rgba(cr,&accent);cairo_paint(cr);
    gtk_widget_draw(widget,cr);cairo_reset_clip(cr);
    strip_round_rect(cr,.5,.5,width-1,height-1,6);
    accent.alpha=.85;gdk_cairo_set_source_rgba(cr,&accent);cairo_set_line_width(cr,1);cairo_stroke(cr);
    cairo_destroy(cr);
    cairo_surface_set_device_offset(surface,-(padding+CLAMP(press_x,0,width)*lift)*scale,
                                   -(padding+CLAMP(press_y,0,height)*lift)*scale);
    gtk_drag_set_icon_surface(context,surface);cairo_surface_destroy(surface);
}
