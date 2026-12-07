"""Small, consistent outline icons for desktop tools and navigation."""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QIcon, QPainter, QPainterPath, QPen, QPixmap, QColor


def icon(name, color, size=24):
    themed={'language':'preferences-desktop-locale','home':'user-home','network':'network-workgroup','displays':'computer',
            'capture':'multimedia-video-player','chip':'xetal-kvm-settings','fusion-settings':'xetal-fusion-settings',
            'theme':'preferences-desktop-theme','terminal':'utilities-terminal','system':'system-shutdown',
            'power':'battery','phone':'smartphone','remote-desktop':'krdc','default-settings':'document-save-all',
            'monitor':'utilities-system-monitor','files':'system-file-manager','folder':'folder','trash':'user-trash'}.get(name)
    if themed:
        candidate=QIcon.fromTheme(themed)
        if not candidate.isNull():return candidate
    pixmap=QPixmap(size*2,size*2);pixmap.fill(Qt.GlobalColor.transparent);pixmap.setDevicePixelRatio(2)
    p=QPainter(pixmap);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.scale(size/24,size/24)
    p.setPen(QPen(QColor(color),1.7,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    def line(x,y,a,b):p.drawLine(QPointF(x,y),QPointF(a,b))
    if name=='home':
        line(3,10,12,3);line(12,3,21,10);line(5,9,5,21);line(19,9,19,21);line(5,21,19,21)
        p.drawRoundedRect(QRectF(9,13,6,8),1,1)
    elif name=='hotkeys':
        p.drawRoundedRect(QRectF(2,5,20,14),3,3)
        for y in (9,12):
            for x in (6,10,14,18):line(x,y,x+.4,y)
        line(7,16,17,16)
    elif name=='audio':
        path=QPainterPath(QPointF(3,9));path.lineTo(7,9);path.lineTo(12,5);path.lineTo(12,19);path.lineTo(7,15);path.lineTo(3,15);path.closeSubpath();p.drawPath(path)
        p.drawArc(QRectF(10,7,9,10),-65*16,130*16);p.drawArc(QRectF(10,3,14,18),-55*16,110*16)
    elif name=='network':
        p.drawArc(QRectF(1,5,22,20),48*16,84*16);p.drawArc(QRectF(5,10,14,13),42*16,96*16)
        p.drawArc(QRectF(9,15,6,5),30*16,120*16);p.drawEllipse(QPointF(12,20),.7,.7)
    elif name=='bluetooth':
        path=QPainterPath(QPointF(11,2));path.lineTo(18,8);path.lineTo(6,18);path.moveTo(11,2);path.lineTo(11,22);path.lineTo(18,16);path.lineTo(6,6);p.drawPath(path)
    elif name=='displays':
        p.drawRoundedRect(QRectF(2,3,20,14),2,2);line(12,17,12,21);line(8,21,16,21)
    elif name=='capture':
        p.drawRoundedRect(QRectF(2,5,14,14),2,2)
        path=QPainterPath(QPointF(16,9));path.lineTo(22,6);path.lineTo(22,18);path.lineTo(16,15);p.drawPath(path)
        p.drawEllipse(QPointF(9,12),3,3)
    elif name=='chip':
        p.drawRoundedRect(QRectF(5,5,14,14),2,2)
        p.drawRect(QRectF(9,9,6,6))
        for n in (8,12,16):
            line(n,2,n,5);line(n,19,n,22);line(2,n,5,n);line(19,n,22,n)
    elif name=='maximize':
        p.drawRect(QRectF(4,4,16,16));line(4,8,20,8)
    elif name=='fusion-settings':
        p.drawRoundedRect(QRectF(2,3,20,14),2,2);line(12,17,12,21);line(8,21,16,21)
        for x,y in ((7,9),(12,12),(17,8)):
            line(x,6,x,y-1.4);line(x,y+1.4,x,14)
            p.drawEllipse(QPointF(x,y),1.4,1.4)
    elif name=='input':
        p.drawRoundedRect(QRectF(6,2,12,20),6,6);line(12,5,12,9);line(6,11,18,11)
    elif name=='theme':
        for x,y in ((6,6),(18,6),(6,18),(18,18)):p.drawEllipse(QPointF(x,y),3.6,3.6)
        p.setBrush(QColor(color));p.drawEllipse(QPointF(18,6),1.7,1.7)
    elif name=='context-menu':
        p.drawRoundedRect(QRectF(3,3,18,18),3,3)
        for y in (8,12,16):line(7,y,7.5,y);line(11,y,17,y)
    elif name=='default-settings':
        p.drawRoundedRect(QRectF(3,3,18,18),2,2);p.drawRect(QRectF(7,3,10,6));p.drawRect(QRectF(7,14,10,7))
    elif name=='default-apps':
        for x,y in ((3,3),(14,3),(3,14)):
            p.drawRoundedRect(QRectF(x,y,7,7),1.4,1.4)
        line(14,18,17,21);line(17,21,22,14)
    elif name=='calendar':
        p.drawRoundedRect(QRectF(3,5,18,17),2,2);line(3,10,21,10);line(8,2,8,7);line(16,2,16,7)
        for x in (8,12,16):p.drawPoint(QPointF(x,15))
    elif name=='terminal':
        p.drawRoundedRect(QRectF(2,4,20,16),2,2);line(6,8,10,12);line(10,12,6,16);line(13,16,18,16)
    elif name=='system':
        line(12,2,12,11);p.drawArc(QRectF(3,4,18,18),125*16,290*16)
    elif name=='monitor':
        p.drawRoundedRect(QRectF(2,3,20,14),2,2);line(12,17,12,21);line(8,21,16,21)
        path=QPainterPath(QPointF(5,11));path.lineTo(8,11);path.lineTo(10,7);path.lineTo(13,14);path.lineTo(15,10);path.lineTo(19,10);p.drawPath(path)
    elif name in ('memory','ram-cache'):
        p.drawRoundedRect(QRectF(2,5,20,13),2,2)
        for x in (6,10,14,18):line(x,18,x,21)
        for x in (5,10,15):p.drawRect(QRectF(x,8,3,6))
    elif name=='drive':
        p.drawRoundedRect(QRectF(3,3,18,18),3,3);line(3,15,21,15);line(16,18,18,18)
        p.drawEllipse(QPointF(11,9),3.4,3.4);line(11,9,15,5)
    elif name=='selection':
        for x,y,sx,sy in ((3,3,1,1),(21,3,-1,1),(3,21,1,-1),(21,21,-1,-1)):
            line(x,y,x+5*sx,y);line(x,y,x,y+5*sy)
        p.setPen(QPen(QColor(color),1,Qt.PenStyle.DotLine));p.drawRect(QRectF(7,7,10,10))
    elif name=='notifications':
        path=QPainterPath(QPointF(4,17));path.lineTo(6,14);path.lineTo(6,9)
        path.cubicTo(6,1,18,1,18,9);path.lineTo(18,14);path.lineTo(20,17);path.closeSubpath();p.drawPath(path)
        p.drawArc(QRectF(9,18,6,4),180*16,180*16)
    elif name=='lock':
        p.drawRoundedRect(QRectF(4,10,16,12),2,2);p.drawArc(QRectF(7,1,10,18),0,180*16)
        p.drawEllipse(QPointF(12,15),1,1);line(12,16,12,18)
    elif name=='sleep':
        path=QPainterPath(QPointF(15,3));path.cubicTo(3,-1,0,18,10,21)
        path.cubicTo(17,23,22,17,21,14);path.cubicTo(13,18,8,7,15,3);p.drawPath(path)
    elif name=='logout':
        line(9,3,3,3);line(3,3,3,21);line(3,21,9,21);line(8,12,22,12)
        line(17,7,22,12);line(22,12,17,17)
    elif name=='restart':
        p.drawArc(QRectF(3,4,18,18),45*16,300*16);line(18,2,18,8);line(18,8,12,8)
    elif name=='microphone':
        p.drawRoundedRect(QRectF(9,2,6,13),3,3);p.drawArc(QRectF(5,6,14,14),180*16,180*16);line(12,20,12,23)
    else:
        p.drawEllipse(QRectF(4,4,16,16));p.drawEllipse(QRectF(9,9,6,6))
    p.end();return QIcon(pixmap)
