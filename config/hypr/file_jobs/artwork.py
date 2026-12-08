"""Original transfer scenes; phase is a repeating 0..1 animation cycle."""
import math
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient


def alpha(color, opacity):
    value = QColor(color); value.setAlpha(round(max(0, min(255, opacity)))); return value


def ghostspectre(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Little couriers carry pages or zipped parcels through crescent gates."""
    left = box.left() + 24
    right = box.right() - 24
    middle = box.center().y()
    moonlight = accent.lighter(152) if surface.lightness() < 128 else accent.darker(145)
    p.save()
    p.setClipRect(box, Qt.ClipOperation.IntersectClip)
    for x in (left, right):
        p.setBrush(surface)
        p.setPen(QPen(alpha(accent, 210), 2))
        p.drawEllipse(QPointF(x, middle), 8, 17)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(alpha(moonlight, 100 + 30*math.cos(math.tau*phase)), 1))
        p.drawArc(QRectF(x-12, middle-20, 24, 40), 84*16, 166*16)
    for index in range(count):
        travel = (phase + index/count) % 1
        direction = -1 if extracting else 1
        x = right - travel*(right-left) if extracting else left + travel*(right-left)
        y = middle - 8*math.sin(math.pi*travel) + 3*math.sin(math.tau*travel)
        opacity = min(1., travel*9, (1-travel)*9)
        p.save()
        p.setOpacity(p.opacity()*opacity)
        p.translate(x, y)
        p.scale(direction, 1)
        if glow:
            mist = QRadialGradient(QPointF(0, 0), 19)
            mist.setColorAt(0, alpha(accent, glow))
            mist.setColorAt(1, alpha(accent, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(mist)
            p.drawEllipse(QPointF(0, 0), 19, 19)
        if trails:
            p.setPen(QPen(alpha(accent, 120), 1.3))
            tail = QPainterPath(QPointF(-9, 2))
            tail.cubicTo(-15, -4, -19, 7, -25, 1)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(tail)
        ghost = QPainterPath(QPointF(-9, 5))
        ghost.cubicTo(-10, -12, 6, -13, 8, -4)
        ghost.cubicTo(8, 0, 9, 4, 12, 5)
        ghost.cubicTo(8, 9, 6, 6, 4, 7)
        ghost.cubicTo(0, 11, -2, 6, -4, 7)
        ghost.quadTo(-8, 10, -9, 5)
        ghost.closeSubpath()
        p.setBrush(moonlight)
        p.setPen(QPen(accent, 1))
        p.drawPath(ghost)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(surface)
        for eye in (0, 5):
            p.drawEllipse(QPointF(eye, -3), 1, 1.6)
        p.translate(7, 6)
        p.scale(.42, .42)
        if archive or extracting:
            p.setBrush(accent)
            p.setPen(QPen(surface, 1.8))
            p.drawRoundedRect(QRectF(-8, -9, 16, 18), 2, 2)
            p.drawLine(QPointF(0, -8), QPointF(0, 7))
        else:
            paper(p, accent)
        p.restore()
    p.restore()


def paper(p, accent, *, technical=False):
    page = QPainterPath(); page.moveTo(-7, -10); page.lineTo(2, -10)
    page.lineTo(8, -4); page.lineTo(8, 10); page.lineTo(-7, 10); page.closeSubpath()
    p.setPen(QPen(accent.lighter(135), 1))
    p.setBrush(alpha(accent, 40) if technical else accent.lighter(180)); p.drawPath(page)
    p.setPen(QPen(accent if technical else accent.darker(175), 1))
    p.drawLine(QPointF(2, -10), QPointF(2, -4)); p.drawLine(QPointF(2, -4), QPointF(8, -4))
    for row in (-1, 3, 7): p.drawLine(QPointF(-4, row), QPointF(4, row))


def folder(p, center, accent, surface, archive=False, technical=False):
    p.save(); p.translate(center)
    p.setPen(QPen(alpha(accent, 85), 1)); p.setBrush(surface)
    p.drawRoundedRect(QRectF(-28, -23, 56, 46), 8 if technical else 15, 8 if technical else 15)
    if archive:
        p.setPen(QPen(accent.lighter(125), 1.2)); p.setBrush(alpha(accent, 25))
        p.drawRoundedRect(QRectF(-13, -15, 26, 30), 3, 3)
        p.setPen(QPen(accent, 2))
        for y in range(-11, 12, 4): p.drawLine(QPointF(-2, y), QPointF(2, y))
    else:
        shape = QPainterPath(); shape.moveTo(-16, 11); shape.lineTo(-16, -12)
        shape.lineTo(-5, -12); shape.lineTo(-1, -7); shape.lineTo(16, -7)
        shape.lineTo(16, 11); shape.closeSubpath()
        fill = QLinearGradient(0, -12, 0, 12)
        fill.setColorAt(0, alpha(accent.lighter(120), 95 if technical else 220))
        fill.setColorAt(1, alpha(accent, 25 if technical else 135))
        p.setPen(QPen(accent.lighter(135), 1)); p.setBrush(fill); p.drawPath(shape)
        p.setPen(QPen(alpha(accent.lighter(160), 150), 1)); p.drawLine(QPointF(-13, -3), QPointF(13, -3))
    p.restore()


def success(p, center, accent):
    p.setPen(QPen(accent, 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(center+QPointF(-7, 0), center+QPointF(-1, 6))
    p.drawLine(center+QPointF(-1, 6), center+QPointF(11, -7))


def prisonbreak(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Orange dossiers cross sliding cell gates with continuous, fading wraps."""
    from prisonbreak import hazard
    p.save();p.setClipRect(box,Qt.ClipOperation.IntersectClip)
    mid=box.center();left=box.left()+25;right=box.right()-25
    steel=QColor('#ded2e6' if surface.lightnessF()<.5 else '#584562')
    amber=QColor('#ffb326');ink=QColor('#291d29')
    opening=.5-.5*math.cos(phase*math.tau)
    for x,zipped in ((left,extracting),(right,archive)):
        gate=QRectF(x-18,mid.y()-25,36,51)
        p.setBrush(surface);p.setPen(QPen(steel,1.3));p.drawRoundedRect(gate,3,3)
        p.save();p.setClipRect(gate.adjusted(3,4,-3,-5),Qt.ClipOperation.IntersectClip)
        p.setPen(QPen(alpha(steel,170),1.6))
        for dx in (-10,-2,6,14):
            bx=x+dx+opening*16;p.drawLine(QPointF(bx,mid.y()-20),QPointF(bx,mid.y()+18))
        p.restore();hazard(p,QRectF(x-15,mid.y()+19,30,4))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(accent);p.drawEllipse(QPointF(x-12,mid.y()-20),1.5,1.5)
        if zipped:
            p.setPen(QPen(steel,1));p.setBrush(amber);p.drawRoundedRect(QRectF(x+6,mid.y()+1,7,9),1,1)
            p.setBrush(Qt.BrushStyle.NoBrush);p.drawArc(QRectF(x+7,mid.y()-3,5,8),0,180*16)
    p.setPen(QPen(alpha(accent,95),1));p.drawLine(QPointF(left+20,mid.y()+23),QPointF(right-20,mid.y()+23))
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    start,end=left+36,right-36
    for index in range(count):
        t=(phase+index/count)%1
        visibility=max(0.,min(1.,t/.14,(1-t)/.14));visibility=visibility*visibility*(3-2*visibility)
        travel=1-t if extracting else t
        x=start+(end-start)*travel;y=mid.y()+2*math.sin(t*math.tau)
        p.save();p.setOpacity(p.opacity()*visibility)
        if trails:
            direction=1 if extracting else -1
            for n in range(1,4):
                p.setPen(QPen(alpha(accent,85/n),1.4));dx=direction*(16+n*6)
                p.drawLine(QPointF(x+dx,y+5),QPointF(x+dx+direction*3,y+5))
        if glow:
            halo=QRadialGradient(QPointF(x,y+16),24);halo.setColorAt(0,alpha(accent,glow));halo.setColorAt(1,alpha(accent,0))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo);p.drawEllipse(QPointF(x,y+16),24,7)
        p.translate(x,y);p.rotate(2*math.sin(t*math.tau))
        shape=QPainterPath(QPointF(-14,-11));shape.lineTo(-4,-11);shape.lineTo(0,-6);shape.lineTo(15,-6);shape.lineTo(13,13);shape.lineTo(-14,13);shape.closeSubpath()
        p.setPen(QPen(ink,1.5));p.setBrush(amber);p.drawPath(shape)
        p.setPen(QPen(QColor('#ffe6a2'),1));p.drawLine(QPointF(-11,-3),QPointF(11,-3))
        p.setPen(QPen(ink,1.2));p.drawLine(QPointF(-4,2),QPointF(5,2));p.drawLine(QPointF(-4,6),QPointF(3,6))
        p.restore()
    p.restore()


def mystery98(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Wax-sealed letters travel between walnut trays, fading at each wrap."""
    p.save();p.setClipRect(box,Qt.ClipOperation.IntersectClip)
    mid=box.center();left=box.left()+25;right=box.right()-25
    ink=QColor('#f3e5c9' if surface.lightnessF()<.5 else '#49311a')
    wax=QColor('#a54535' if surface.lightnessF()<.5 else '#7a2b25')
    for x,zipped in ((left,extracting),(right,archive)):
        p.setBrush(surface);p.setPen(QPen(accent,1.2))
        p.drawRect(QRectF(x-20,mid.y()-23,40,47))
        for y in (-15,-5,5):
            p.setBrush(alpha(ink,45));p.setPen(QPen(alpha(ink,130),.7))
            p.drawRect(QRectF(x-15,mid.y()+y,30,9))
            p.setPen(QPen(accent,1.5));p.drawLine(QPointF(x-5,mid.y()+y+6),QPointF(x+5,mid.y()+y+6))
        if zipped:
            p.setBrush(wax);p.setPen(QPen(ink,.8));p.drawEllipse(QPointF(x+11,mid.y()+15),4,4)
    p.setPen(QPen(alpha(accent,105),1))
    p.drawLine(QPointF(left+22,mid.y()+22),QPointF(right-22,mid.y()+22))
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    start,end=left+39,right-39
    for index in range(count):
        t=(phase+index/count)%1
        visibility=max(0.,min(1.,t/.14,(1-t)/.14))
        visibility=visibility*visibility*(3-2*visibility)
        travel=1-t if extracting else t
        x=start+(end-start)*travel;y=mid.y()+2*math.sin(t*math.tau)
        p.save();p.setOpacity(p.opacity()*visibility)
        if trails:
            direction=1 if extracting else -1
            for n in range(1,4):
                p.setPen(QPen(alpha(accent,65/n),.8))
                p.drawLine(QPointF(x+direction*(18+n*5),y),QPointF(x+direction*(21+n*5),y))
        if glow:
            halo=QRadialGradient(QPointF(x,y+15),22)
            halo.setColorAt(0,alpha(accent,glow*.65));halo.setColorAt(1,alpha(accent,0))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo);p.drawEllipse(QPointF(x,y+15),22,7)
        p.translate(x,y);p.rotate(3*math.sin(t*math.tau))
        p.setBrush(QColor('#ead7b2'));p.setPen(QPen(QColor('#70512d'),1))
        p.drawRect(QRectF(-15,-10,30,21))
        p.drawLine(QPointF(-15,-10),QPointF(0,3));p.drawLine(QPointF(0,3),QPointF(15,-10))
        p.setPen(QPen(QColor('#f3d29b'),.7));p.setBrush(wax);p.drawEllipse(QPointF(0,2),3.6,3.6)
        p.restore()
    p.restore()


def ghostbusters(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Slime couriers carry pages between two ghost traps, without wrap jumps."""
    from ghostbusters import little_ghost
    p.save();p.setClipRect(box,Qt.ClipOperation.IntersectClip)
    mid=box.center();left=box.left()+25;right=box.right()-25
    warm=QColor('#ffb52e' if surface.lightnessF()<.5 else '#785100')
    for x,zipped in ((left,extracting),(right,archive)):
        p.setBrush(surface);p.setPen(QPen(accent,1.2))
        p.drawRoundedRect(QRectF(x-19,mid.y()-18,38,40),5,5)
        p.setBrush(alpha(accent,40));p.drawRoundedRect(QRectF(x-16,mid.y()-15,32,23),3,3)
        p.setPen(QPen(warm,2))
        for dx in (-12,-4,4,12):p.drawLine(QPointF(x+dx-2,mid.y()+14),QPointF(x+dx+2,mid.y()+19))
        p.save();p.translate(x,mid.y()-4);p.scale(.58,.58)
        if zipped:
            p.setPen(QPen(accent,2));p.setBrush(alpha(accent,25));p.drawRoundedRect(QRectF(-12,-14,24,28),3,3)
            for y in (-9,-3,3,9):p.drawLine(QPointF(-3,y),QPointF(3,y))
        else:paper(p,accent,technical=True)
        p.restore()
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(alpha(accent,180+55*math.sin(phase*math.tau)))
        p.drawEllipse(QPointF(x+12,mid.y()-11),1.8,1.8)
    start,end=left+28,right-28
    p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(alpha(accent,80),1.2))
    rail=QPainterPath(QPointF(start,mid.y()+24))
    for j in range(1,51):
        x=start+(end-start)*j/50
        rail.lineTo(x,mid.y()+24+1.4*math.sin(j/50*math.tau*3+phase*math.tau))
    p.drawPath(rail)
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    for index in range(max(1,count)):
        t=(phase+index/max(1,count))%1
        fade=min(1.,t/.16,(1-t)/.16);fade=fade*fade*(3-2*fade)
        travel=1-t if extracting else t;direction=-1 if extracting else 1
        x=start+(end-start)*travel;y=mid.y()-4-6*math.sin(travel*math.pi)
        p.save();p.setOpacity(p.opacity()*fade)
        if glow:
            halo=QRadialGradient(QPointF(x,y),25)
            halo.setColorAt(0,alpha(accent,glow));halo.setColorAt(1,alpha(accent,0))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo);p.drawEllipse(QPointF(x,y),25,25)
        if trails:
            p.setPen(Qt.PenStyle.NoPen)
            for j in range(1,5):
                p.setBrush(alpha(accent,90/(j+1)))
                p.drawEllipse(QPointF(x-direction*j*6,y+4+2*math.sin(t*math.tau+j)),2.5-j*.3,2.5-j*.3)
        little_ghost(p,QPointF(x,y-2),22,accent,surface)
        p.translate(x+direction*7,y+10);p.scale(.46,.46);paper(p,accent,technical=True)
        p.restore()
    p.restore()


def _integra_pose(t, start, span, middle, amplitude):
    """A rounded zigzag with a little sideways slip at each drifting apex."""
    envelope=math.sin(math.pi*t);wave=math.tau*2*t
    sway=envelope*math.sin(wave)
    slope=amplitude*(math.pi*math.cos(math.pi*t)*math.sin(wave)
                     +math.tau*2*envelope*math.cos(wave))
    slip=.42*sway
    heading=math.atan2(slope,max(1.,span))+slip
    return QPointF(start+span*t,middle+amplitude*sway),heading,slip


def _integra_wheel(point, heading, scale, side):
    # The skid ends at the actual rear tire, including the car's drifting yaw.
    x,y=-11*scale,side*9*scale
    c,s=math.cos(heading),math.sin(heading)
    return point+QPointF(x*c-y*s,x*s+y*c)


def _integra_car(p, accent, slip, zipped):
    """An overhead pearl DC2 silhouette, pointing right in local coordinates."""
    ink=QColor('#17172b');pearl=QColor('#faf2f5');rose=QColor('#db89a7')
    # The front tires countersteer while the body slides across its path.
    for x in (-11,10):
        for y in (-9,9):
            p.save();p.translate(x,y)
            if x>0:p.rotate(-math.degrees(slip)*1.25)
            p.setPen(QPen(alpha(accent,110),.6));p.setBrush(ink)
            p.drawRoundedRect(QRectF(-3.5,-1.8,7,3.6),1,1);p.restore()
    body=QPainterPath(QPointF(-20,-5))
    body.cubicTo(-20,-8,-15,-9,-9,-9);body.lineTo(12,-8)
    body.cubicTo(19,-8,21,-5,21,0);body.cubicTo(21,5,19,8,12,8)
    body.lineTo(-9,9);body.cubicTo(-15,9,-20,8,-20,5);body.closeSubpath()
    finish=QLinearGradient(-12,-9,8,10)
    finish.setColorAt(0,pearl);finish.setColorAt(.48,QColor('#e9dcec'))
    finish.setColorAt(1,QColor('#b69bc8'))
    p.setBrush(finish);p.setPen(QPen(accent.darker(135),.9));p.drawPath(body)
    p.setBrush(ink);p.setPen(QPen(alpha(accent,180),.6))
    windscreen=QPainterPath(QPointF(4,-5.5));windscreen.lineTo(8,-6)
    windscreen.quadTo(10,0,8,6);windscreen.lineTo(4,5.5);windscreen.closeSubpath();p.drawPath(windscreen)
    rear=QPainterPath(QPointF(-7,-5.4));rear.lineTo(-13,-5.8)
    rear.quadTo(-15,0,-13,5.8);rear.lineTo(-7,5.4);rear.closeSubpath();p.drawPath(rear)
    for y in (-7,7):p.drawLine(QPointF(-6,y),QPointF(4,y))
    p.setPen(QPen(alpha(accent.darker(150),100),.6));p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(10,-5,6,10),1.8,1.8)
    # Rear wing, rose tail lamps and the Integra's four round headlights.
    p.setBrush(pearl);p.setPen(QPen(accent.darker(130),.7))
    p.drawRoundedRect(QRectF(-18,-10,2.4,20),.7,.7)
    p.setPen(Qt.PenStyle.NoPen);p.setBrush(rose)
    for y in (-6,3):p.drawRoundedRect(QRectF(-20,y,1.6,3),.5,.5)
    p.setPen(QPen(QColor('#8b728d'),.5));p.setBrush(QColor('#fff5d9'))
    for y in (-5.1,-2.5,2.5,5.1):p.drawEllipse(QPointF(18,y),1.2,1.05)
    # Keep the file/archive cue on the roof instead of obscuring the silhouette.
    p.save();p.translate(-1.5,0);p.rotate(90);p.scale(.34,.34)
    if zipped:
        p.setPen(QPen(accent.darker(150),1.5));p.setBrush(pearl)
        p.drawRoundedRect(QRectF(-7,-10,14,20),2,2)
        for y in range(-7,8,4):p.drawLine(QPointF(-2,y),QPointF(2,y))
    else:paper(p,accent.darker(145),technical=True)
    p.restore()


def integra(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Overhead pearl cars drift between folders, leaving fading twin tire marks.

    Every mark samples a past rear-wheel position on the same continuous route.
    Cars, smoke and marks fade together before a wrap; no trail crosses a reset.
    """
    p.save();p.setClipRect(box,Qt.ClipOperation.IntersectClip)
    mid=box.center();left=box.left()+29;right=box.right()-29
    start,end=left+33,right-33;span=max(1.,end-start)
    scale=min(1.,max(.1,box.height()/58))
    amplitude=12*scale
    p.setPen(QPen(alpha(accent,38),.8))
    for offset in (-box.height()/2+3,box.height()/2-3):
        p.drawLine(QPointF(start,mid.y()+offset),QPointF(end,mid.y()+offset))
    if not result:
        cars=[]
        p.save()
        # Mirror the entire route for extraction, including steering and skids.
        if extracting:p.translate(2*mid.x(),0);p.scale(-1,1)
        for index in range(max(1,count)):
            t=(phase+index/max(1,count))%1
            fade=max(0.,min(1.,t/.17,(1-t)/.17));fade=fade*fade*(3-2*fade)
            point,heading,slip=_integra_pose(t,start,span,mid.y(),amplitude)
            cars.append((point,heading,slip,fade))
            if not trails or not fade:continue
            p.save();p.setOpacity(p.opacity()*fade)
            history=min(t,.42);steps=32
            tracks=[QPainterPath(),QPainterPath()];smoke=[]
            # Draw all skids beneath all cars, so another car cannot get a
            # tire mark painted over its roof at higher packet densities.
            for step in range(steps+1):
                past=t-history+history*step/steps;age=(t-past)/.42
                position,angle,_=_integra_pose(past,start,span,mid.y(),amplitude)
                wheels=[_integra_wheel(position,angle,scale,side) for side in (-1,1)]
                strength=max(0.,1-age)**1.6*min(1.,past/.14)
                for track,wheel in zip(tracks,wheels):
                    if step:track.lineTo(wheel)
                    else:track.moveTo(wheel)
                if step%5==0 and .04<age<.48:
                    smoke.append((wheels,age,strength))
            # One gradient stroke per track avoids darker dots at segment joins.
            p.setBrush(Qt.BrushStyle.NoBrush)
            for track in tracks:
                for color,width,opacity in ((accent,3.5,65),(QColor('#080a14'),1.65,190)):
                    ink=QLinearGradient(track.pointAtPercent(0),track.pointAtPercent(1))
                    for stop in range(9):
                        fraction=stop/8;past=t-history*(1-fraction);age=(t-past)/.42
                        ink.setColorAt(fraction,alpha(color,opacity*max(0.,1-age)**1.6*min(1.,past/.14)))
                    p.setPen(QPen(QBrush(ink),width*scale,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
                    p.drawPath(track)
            p.setPen(Qt.PenStyle.NoPen)
            for wheels,age,strength in smoke:
                p.setBrush(alpha(accent.lighter(120),26*strength))
                for wheel in wheels:p.drawEllipse(wheel,(2+age*7)*scale,(1.5+age*5)*scale)
            p.restore()
        for point,heading,slip,fade in cars:
            p.save();p.setOpacity(p.opacity()*fade)
            p.translate(point);p.rotate(math.degrees(heading));p.scale(scale,scale)
            if glow:
                halo=QRadialGradient(QPointF(0,0),26)
                halo.setColorAt(0,alpha(accent,glow));halo.setColorAt(1,alpha(accent,0))
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo);p.drawEllipse(QPointF(0,0),26,19)
            _integra_car(p,accent,slip,archive or extracting)
            p.restore()
        p.restore()
    # Endpoints stay in the foreground as the cars arrive and fade away.
    for x,zipped in ((left,extracting),(right,archive)):
        folder(p,QPointF(x,mid.y()),accent,surface,archive=zipped)
    if result=='done':success(p,mid,accent)
    p.restore()


def hp4(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Documents race along a pit lane; fading wraps avoid visible jumps."""
    p.save();p.setClipRect(box,Qt.ClipOperation.IntersectClip)
    mid=box.center();left=box.left()+29;right=box.right()-29
    for x,zipped in ((left,extracting),(right,archive)):
        folder(p,QPointF(x,mid.y()),accent,surface,archive=zipped,technical=True)
    start,end=left+30,right-30
    p.setPen(QPen(alpha(accent,100),1));p.setBrush(Qt.BrushStyle.NoBrush)
    for y in (mid.y()-19,mid.y()+19):p.drawLine(QPointF(start,y),QPointF(end,y))
    p.setPen(QPen(alpha(QColor('#dbe5f3'),75),.8))
    for i in range(12):
        x=start+(end-start)*i/12;p.drawLine(QPointF(x,mid.y()+24),QPointF(x+4,mid.y()+20))
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    for index in range(max(1,count)):
        t=(phase+index/max(1,count))%1
        fade=max(0.,min(1.,t/.14,(1-t)/.14));fade=fade*fade*(3-2*fade)
        travel=1-t if extracting else t;direction=-1 if extracting else 1
        x=start+(end-start)*travel;y=mid.y()
        p.save();p.setOpacity(p.opacity()*fade)
        if glow:
            halo=QRadialGradient(QPointF(x,y),20);halo.setColorAt(0,alpha(accent,glow));halo.setColorAt(1,alpha(accent,0))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo);p.drawEllipse(QPointF(x,y),20,17)
        if trails:
            for n in range(3):
                p.setPen(QPen(alpha(accent,100-n*25),1));p.drawLine(QPointF(x-direction*12,y-5+n*5),QPointF(x-direction*(23+n*4),y-5+n*5))
        p.translate(x,y)
        if archive or extracting:
            p.setPen(QPen(accent,1.2));p.setBrush(surface);p.drawRoundedRect(QRectF(-7,-10,14,20),2,2)
            for yy in range(-7,7,4):p.drawLine(QPointF(-2,yy),QPointF(2,yy))
        else:paper(p,accent,technical=True)
        p.restore()
    p.restore()


def amazon(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Gold documents drift on leaves across an emerald river.

    The entire packet, wake and halo fade together at each wrap. River motion
    uses whole revolutions, so the clock can loop without a discontinuity.
    """
    from amazon import leaf
    p.save();p.setClipRect(box,Qt.ClipOperation.IntersectClip)
    mid=box.center();left=box.left()+29;right=box.right()-29
    gold=QColor('#edcd76' if surface.lightnessF()<.5 else '#886317')
    green=QColor('#245c35' if surface.lightnessF()<.5 else '#b7d298')
    for x,zipped in ((left,extracting),(right,archive)):
        folder(p,QPointF(x,mid.y()),gold,surface,archive=zipped,technical=True)
        leaf(p,QPointF(x+16,mid.y()+16),11,gold,green)
    start,end=left+29,right-29
    p.setBrush(Qt.BrushStyle.NoBrush)
    for row in range(3):
        wave=QPainterPath()
        for i in range(51):
            x=start+(end-start)*i/50
            y=mid.y()+20+row*4+1.4*math.sin(i/50*math.tau*2-phase*math.tau+row)
            if i:wave.lineTo(x,y)
            else:wave.moveTo(x,y)
        p.setPen(QPen(alpha(gold,65-row*13),.8));p.drawPath(wave)
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    count=max(1,count)
    for index in range(count):
        t=(phase+index/count)%1
        fade=max(0.,min(1.,t/.16,(1-t)/.16));fade=fade*fade*(3-2*fade)
        travel=1-t if extracting else t;direction=-1 if extracting else 1
        x=start+(end-start)*travel;y=mid.y()+2*math.sin(t*math.tau)
        p.save();p.setOpacity(p.opacity()*fade)
        if glow:
            halo=QRadialGradient(QPointF(x,y+7),22)
            halo.setColorAt(0,alpha(accent,glow));halo.setColorAt(1,alpha(accent,0))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo);p.drawEllipse(QPointF(x,y+7),22,12)
        if trails:
            p.setBrush(Qt.BrushStyle.NoBrush)
            for n in range(1,4):
                tx=x-direction*(16+n*6)
                p.setPen(QPen(alpha(gold,90/n),.8))
                p.drawArc(QRectF(tx-4,y+7,8,5),0,180*16)
        leaf(p,QPointF(x,y+6),30,gold,green,35+4*math.sin(t*math.tau))
        p.translate(x,y-4)
        if archive or extracting:
            p.setPen(QPen(gold,1.1));p.setBrush(surface)
            p.drawRoundedRect(QRectF(-8,-10,16,18),2,2)
            for yy in range(-7,7,4):p.drawLine(QPointF(-2,yy),QPointF(2,yy))
        else:
            p.scale(.65,.65);paper(p,gold,technical=True)
        p.restore()
    p.restore()


def leviathan(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Documents and puzzle cubes pass between brass labyrinth gateways.

    A phase is a whole journey. Packets and their entire trails fade together
    before each wrap, while gateway lights use complete periodic revolutions.
    """
    from leviathan import puzzle_cube
    p.save();p.setClipRect(box,Qt.ClipOperation.IntersectClip)
    mid=box.center();left=box.left()+29;right=box.right()-29
    brass=QColor('#dac09a' if surface.lightnessF()<.5 else '#76562e')
    for x,zipped in ((left,extracting),(right,archive)):
        portal=QPainterPath(QPointF(x-19,mid.y()+23));portal.lineTo(x-19,mid.y()-13)
        portal.lineTo(x,mid.y()-27);portal.lineTo(x+19,mid.y()-13);portal.lineTo(x+19,mid.y()+23);portal.closeSubpath()
        p.setBrush(surface);p.setPen(QPen(brass,1.2));p.drawPath(portal)
        p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(alpha(brass,100),.8))
        p.drawRect(QRectF(x-15,mid.y()-11,30,30))
        if zipped:puzzle_cube(p,QPointF(x,mid.y()+3),21,brass,accent,surface)
        else:
            p.save();p.translate(x,mid.y()+3);p.scale(.7,.7);paper(p,brass,technical=True);p.restore()
        intensity=155+65*math.sin(phase*math.tau)
        p.setBrush(alpha(accent,intensity));p.setPen(QPen(brass,.7))
        jewel=QPainterPath(QPointF(x,mid.y()-23));jewel.lineTo(x+3,mid.y()-19);jewel.lineTo(x,mid.y()-15);jewel.lineTo(x-3,mid.y()-19);jewel.closeSubpath();p.drawPath(jewel)
    start,end=left+28,right-28
    p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(alpha(brass,90),.8))
    for y in (mid.y()+19,mid.y()+23):p.drawLine(QPointF(start,y),QPointF(end,y))
    for i in range(10):
        x=start+(end-start)*(i+.5)/10
        p.drawLine(QPointF(x-4,mid.y()+19),QPointF(x,mid.y()+23))
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    for index in range(max(1,count)):
        t=(phase+index/max(1,count))%1
        fade=min(1.,t/.14,(1-t)/.14);fade=fade*fade*(3-2*fade)
        travel=1-t if extracting else t;direction=-1 if extracting else 1
        x=start+(end-start)*travel;y=mid.y()-5-7*math.sin(travel*math.pi)
        p.save();p.setOpacity(p.opacity()*fade)
        if glow:
            halo=QRadialGradient(QPointF(x,y),23);halo.setColorAt(0,alpha(accent,glow));halo.setColorAt(1,alpha(accent,0))
            p.setBrush(halo);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(x,y),23,23)
        if trails:
            for n in range(1,4):
                tx=x-direction*(10+n*7);ty=y+math.sin(t*math.tau+n)*2
                p.setPen(QPen(alpha(brass,130/n),.8));p.setBrush(alpha(accent,70/n))
                shard=QPainterPath(QPointF(tx,ty-2));shard.lineTo(tx+2,ty);shard.lineTo(tx,ty+2);shard.lineTo(tx-2,ty);shard.closeSubpath();p.drawPath(shard)
        if archive or extracting:puzzle_cube(p,QPointF(x,y),25,brass,accent,surface)
        else:
            p.translate(x,y);p.rotate(4*math.sin(t*math.tau));paper(p,brass,technical=True)
            p.setPen(QPen(accent,1.4));p.drawLine(QPointF(-4,7),QPointF(4,7))
        p.restore()
    p.restore()


def polaris(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Glass document capsules cross a polar arc between orbital gateways.

    Phase is one complete cycle. Each capsule, trail and halo fades together
    before its own wrap; the secondary orbit makes one complete revolution.
    """
    p.save(); mid=box.center(); left=box.left()+31; right=box.right()-31
    ice=QColor('#def8ff' if surface.lightnessF()<.5 else '#25466a')
    violet=QColor('#aa98ee' if surface.lightnessF()<.5 else '#65529b')
    route=QPainterPath(QPointF(left+25,mid.y()+7))
    route.cubicTo(left+95,mid.y()-23,right-95,mid.y()-23,right-25,mid.y()+7)
    p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(alpha(accent,55),1));p.drawPath(route)
    for x,zipped in ((left,extracting),(right,archive)):
        folder(p,QPointF(x,mid.y()),accent,surface,zipped,True)
        p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(alpha(violet,150),1))
        p.drawEllipse(QRectF(x-24,mid.y()-8,48,16))
        angle=phase*math.tau
        dot=QPointF(x+24*math.cos(angle),mid.y()+8*math.sin(angle))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(ice);p.drawEllipse(dot,1.6,1.6)
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    start,end=left+31,right-31
    for index in range(max(1,count)):
        t=(phase+index/max(1,count))%1
        fade=min(1.,t/.13,(1-t)/.13);fade=fade*fade*(3-2*fade)
        travel=1-t if extracting else t
        x=start+(end-start)*travel;y=mid.y()+7-22*math.sin(travel*math.pi)
        p.save();p.setOpacity(p.opacity()*fade)
        if glow:
            halo=QRadialGradient(QPointF(x,y),23)
            halo.setColorAt(0,alpha(accent,glow));halo.setColorAt(1,alpha(accent,0))
            p.setBrush(halo);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(x,y),23,23)
        if trails:
            for n in range(1,5):
                trail=travel+(1 if extracting else -1)*n*.018
                tx=start+(end-start)*trail;ty=mid.y()+7-22*math.sin(trail*math.pi)
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(alpha(violet,110/n));p.drawEllipse(QPointF(tx,ty),2,2)
        p.translate(x,y)
        glass=QLinearGradient(0,-16,0,16);glass.setColorAt(0,alpha(ice,90));glass.setColorAt(.45,surface);glass.setColorAt(1,alpha(violet,100))
        p.setBrush(glass);p.setPen(QPen(accent,1));p.drawRoundedRect(QRectF(-12,-16,24,32),8,8)
        p.scale(.75,.75);paper(p,accent,technical=True)
        if archive or extracting:
            p.setPen(QPen(violet,1.5))
            for py in (-6,-2,2,6):p.drawLine(QPointF(-1,py),QPointF(2,py))
        p.restore()
    p.restore()


def starcraft(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Psionic cargo jumps between two faceted pylons, fading through every wrap."""
    p.save();p.setClipRect(box,Qt.ClipOperation.IntersectClip)
    mid=box.center();left=box.left()+28;right=box.right()-28
    metal=QColor('#b6ccdf' if surface.lightnessF()<.5 else '#486b85')
    gold=QColor('#dfba72' if surface.lightnessF()<.5 else '#77521d')
    pulse=.75+.25*math.sin(phase*math.tau)
    for x,zipped in ((left,extracting),(right,archive)):
        p.save();p.translate(x,mid.y())
        crystal=QPainterPath(QPointF(0,-25))
        for px,py in ((10,-5),(7,14),(0,24),(-7,14),(-10,-5)):crystal.lineTo(px,py)
        crystal.closeSubpath()
        p.setPen(QPen(accent,1.4));p.setBrush(alpha(accent,50+40*pulse));p.drawPath(crystal)
        p.setPen(QPen(metal,1));p.drawLine(QPointF(0,-23),QPointF(0,22));p.drawLine(QPointF(-9,-5),QPointF(9,-5))
        p.setPen(QPen(gold,2));p.drawLine(QPointF(-13,21),QPointF(-10,5));p.drawLine(QPointF(13,21),QPointF(10,5))
        p.drawLine(QPointF(-16,26),QPointF(16,26))
        if zipped:
            p.setPen(QPen(gold,1.4))
            for dy in range(-12,13,4):p.drawLine(QPointF(-2,dy),QPointF(2,dy))
        p.restore()
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    for index in range(count):
        t=(phase+index/count)%1
        fade=max(0.,min(1.,t/.17,(1-t)/.17));fade=fade*fade*(3-2*fade)
        u=1-t if extracting else t;direction=-1 if extracting else 1
        x=left+20+(right-left-40)*u;y=mid.y()+math.sin(t*math.tau)*5
        p.save();p.setOpacity(p.opacity()*fade)
        if trails:
            for dy in (-4,4):
                beam=QLinearGradient(x-direction*40,y,x,y)
                beam.setColorAt(0,alpha(accent,0));beam.setColorAt(1,alpha(accent,150))
                p.setPen(QPen(beam,1.4));p.drawLine(QPointF(x-direction*40,y+dy),QPointF(x-direction*8,y+dy))
        if glow:
            halo=QRadialGradient(QPointF(x,y),22);halo.setColorAt(0,alpha(accent,glow));halo.setColorAt(1,alpha(accent,0))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo);p.drawEllipse(QPointF(x,y),22,18)
        p.translate(x,y);p.rotate(math.sin(t*math.tau)*4)
        cargo=QPainterPath(QPointF(-8,-9))
        for px,py in ((5,-9),(9,-5),(9,9),(-5,9),(-9,5),(-9,-5)):cargo.lineTo(px,py)
        cargo.closeSubpath();p.setBrush(surface);p.setPen(QPen(metal,1.3));p.drawPath(cargo)
        p.setPen(QPen(accent,2));p.drawLine(QPointF(-4,-4),QPointF(4,-4));p.drawLine(QPointF(-4,4),QPointF(4,4))
        if archive or extracting:
            p.setPen(QPen(gold,1.2))
            for dy in (-6,-2,2,6):p.drawLine(QPointF(-1,dy),QPointF(1,dy))
        p.restore()
    p.restore()


def mortalkombat2(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Documents cross jade portals; packets and soul trails fade at each wrap."""
    p.save();p.setClipRect(box,Qt.ClipOperation.IntersectClip)
    mid=box.center();left=box.left()+28;right=box.right()-28
    gold=QColor('#e4c474' if surface.lightnessF()<.5 else '#806127')
    for x,zipped in ((left,extracting),(right,archive)):
        p.setBrush(surface);p.setPen(QPen(gold,1.5));p.drawEllipse(QPointF(x,mid.y()),18,28)
        p.setBrush(alpha(accent,25));p.setPen(QPen(accent,1.2));p.drawEllipse(QPointF(x,mid.y()),14,24)
        for j in range(3):
            angle=(phase+j/3)*math.tau
            p.setBrush(gold);p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(x+15*math.cos(angle),mid.y()+25*math.sin(angle)),1.5,1.5)
        p.setPen(QPen(gold,1.5))
        if zipped:
            for dy in range(-10,13,4):p.drawLine(QPointF(x-2,mid.y()+dy),QPointF(x+2,mid.y()+dy))
        else:
            for dx in (-3,3):p.drawLine(QPointF(x+dx,mid.y()-10),QPointF(x+dx,mid.y()+10))
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    start,end=left+18,right-18
    for index in range(count):
        t=(phase+index/count)%1
        fade=max(0.,min(1.,t/.15,(1-t)/.15));fade=fade*fade*(3-2*fade)
        u=1-t if extracting else t;direction=-1 if extracting else 1
        x=start+(end-start)*u;y=mid.y()-math.sin(u*math.pi)*9
        p.save();p.setOpacity(p.opacity()*fade)
        if trails:
            soul=QPainterPath(QPointF(x-direction*8,y+2))
            soul.cubicTo(x-direction*18,y-10,x-direction*24,y+10,x-direction*36,y)
            p.setPen(QPen(alpha(accent,135),2));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(soul)
        if glow:
            halo=QRadialGradient(QPointF(x,y),22);halo.setColorAt(0,alpha(accent,glow));halo.setColorAt(1,alpha(accent,0))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo);p.drawEllipse(QPointF(x,y),22,20)
        p.translate(x,y);p.rotate(math.sin(t*math.tau)*5);paper(p,gold,technical=True)
        p.setPen(QPen(accent,1.5));p.drawLine(QPointF(-5,7),QPointF(5,7))
        if archive or extracting:
            for dy in (-6,-2,2):p.drawLine(QPointF(-1,dy),QPointF(2,dy))
        p.restore()
    p.restore()


def facadasexu(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Ivory documents follow an incense ribbon between two copper candle stands.

    Packets, smoke tails and halos share one fade envelope at every wrap.
    Candle flames and the ribbon each use whole periods of the 0..1 clock.
    """
    p.save();mid=box.center();left=box.left()+26;right=box.right()-26
    ink=QColor('#f2e6cc' if surface.lightnessF()<.5 else '#503020')
    copper=QColor('#c78c60' if surface.lightnessF()<.5 else '#854a2c')
    for x,zipped in ((left,extracting),(right,archive)):
        p.setPen(QPen(copper,1.2));p.setBrush(surface)
        p.drawRoundedRect(QRectF(x-15,mid.y()-4,30,28),5,5)
        p.drawLine(QPointF(x-18,mid.y()+24),QPointF(x+18,mid.y()+24))
        for dx,height in ((-9,14),(0,22),(9,14)):
            y=mid.y()-4-height
            p.setPen(QPen(copper,.8));p.setBrush(ink if dx==0 else accent)
            p.drawRoundedRect(QRectF(x+dx-2.5,y,5,height),1,1)
            flame=QPainterPath(QPointF(x+dx,y-8-1.1*math.sin(phase*math.tau+dx)))
            flame.cubicTo(x+dx-5,y-2,x+dx+3,y,x+dx,y-8-1.1*math.sin(phase*math.tau+dx))
            p.fillPath(flame,copper)
        p.setPen(QPen(accent,1.4))
        if zipped:
            for y in (-1,4,9,14,19):p.drawLine(QPointF(x-1,mid.y()+y),QPointF(x+2,mid.y()+y))
        else:
            p.drawLine(QPointF(x,mid.y()+1),QPointF(x,mid.y()+18))
            path=QPainterPath(QPointF(x-6,mid.y()+3));path.cubicTo(x-6,mid.y()+14,x+6,mid.y()+14,x+6,mid.y()+3);p.drawPath(path)
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    start,end=left+25,right-25
    ribbon=QPainterPath()
    for i in range(81):
        u=i/80;x=start+(end-start)*u
        y=mid.y()+14+math.sin(u*math.tau+phase*math.tau)*3*math.sin(u*math.pi)
        if i==0:ribbon.moveTo(x,y)
        else:ribbon.lineTo(x,y)
    p.setPen(QPen(alpha(copper,90),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(ribbon)
    for index in range(count):
        t=(phase+index/count)%1
        fade=max(0.,min(1.,t/.14,(1-t)/.14));fade=fade*fade*(3-2*fade)
        u=1-t if extracting else t;direction=-1 if extracting else 1
        x=start+(end-start)*u;y=mid.y()-5-math.sin(u*math.pi)*9
        p.save();p.setOpacity(p.opacity()*fade)
        if trails:
            smoke=QPainterPath(QPointF(x-direction*8,y+5))
            smoke.cubicTo(x-direction*16,y-5,x-direction*25,y+10,x-direction*34,y+3)
            p.setPen(QPen(alpha(ink,75),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(smoke)
        if glow:
            halo=QRadialGradient(QPointF(x,y),20);halo.setColorAt(0,alpha(copper,glow));halo.setColorAt(1,alpha(copper,0))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo);p.drawEllipse(QPointF(x,y),20,18)
        p.translate(x,y);p.rotate(math.sin(t*math.tau)*6);paper(p,ink,technical=True)
        p.setPen(QPen(accent,1.5));p.drawLine(QPointF(-5,7),QPointF(5,7))
        if archive or extracting:
            for dy in (-6,-2,2):p.drawLine(QPointF(-1,dy),QPointF(2,dy))
        p.restore()
    p.restore()


def infernalencore(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Documents ride a sound wave between two brass amplifier cabinets.

    Each document, halo and note trail fades as one at its own route wrap.
    The wave and tilt use whole periods so phase zero and one render alike.
    """
    p.save();mid=box.center();left=box.left()+31;right=box.right()-31
    ink=QColor('#f4dfbd' if surface.lightnessF()<.5 else '#503329')
    for x,zipped in ((left,extracting),(right,archive)):
        case=QRectF(x-21,mid.y()-27,42,54)
        p.setBrush(surface);p.setPen(QPen(ink,1.3));p.drawRoundedRect(case,3,3)
        p.setPen(QPen(alpha(ink,180),1));p.drawLine(case.topLeft()+QPointF(3,9),case.topRight()+QPointF(-3,9))
        for dx in (-12,-5,2):
            p.setBrush(ink);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(x+dx,mid.y()-22),1.3,1.3)
        p.setBrush(accent);p.drawEllipse(QPointF(x+13,mid.y()-22),1.8,1.8)
        for y in (-8,13):
            p.setBrush(alpha(ink,22));p.setPen(QPen(alpha(ink,150),1));p.drawEllipse(QPointF(x,mid.y()+y),8,8)
            p.setBrush(alpha(accent,110));p.drawEllipse(QPointF(x,mid.y()+y),2,2)
        for dx in (-17,17):
            for dy in (-24,24):
                p.setBrush(ink);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(x+dx,mid.y()+dy),.9,.9)
        if zipped:
            p.setPen(QPen(accent,1.5))
            for dy in range(-14,23,5):p.drawLine(QPointF(x+14,mid.y()+dy),QPointF(x+17,mid.y()+dy))
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    start,end=left+27,right-27
    wave=QPainterPath()
    for i in range(81):
        t=i/80;x=start+(end-start)*t
        y=mid.y()+15+math.sin(t*math.tau*2+phase*math.tau)*3*math.sin(t*math.pi)
        if i==0:wave.moveTo(x,y)
        else:wave.lineTo(x,y)
    p.setPen(QPen(alpha(accent,95),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(wave)
    for index in range(count):
        t=(phase+index/count)%1
        fade=min(1.,t/.12,(1-t)/.12);fade=fade*fade*(3-2*fade)
        travel=1-t if extracting else t;direction=-1 if extracting else 1
        x=start+(end-start)*travel;y=mid.y()-7-math.sin(travel*math.pi)*8
        p.save();p.setOpacity(p.opacity()*fade)
        if trails:
            p.setPen(QPen(alpha(ink,110),1));p.setBrush(alpha(accent,115))
            for n in range(1,4):
                nx=x-direction*(12+n*9);ny=y+4+math.sin(t*math.tau+n)*3
                p.drawEllipse(QPointF(nx,ny),2,1.4);p.drawLine(QPointF(nx+2,ny),QPointF(nx+2,ny-6))
        if glow:
            halo=QRadialGradient(QPointF(x,y),22);halo.setColorAt(0,alpha(accent,glow));halo.setColorAt(1,alpha(accent,0))
            p.setBrush(halo);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(x,y),22,18)
        p.translate(x,y);p.rotate(math.sin(t*math.tau)*9);paper(p,ink,technical=True)
        p.setPen(QPen(accent,1.8));p.drawLine(QPointF(-5,7),QPointF(5,7))
        if archive or extracting:
            for dy in range(-6,6,4):p.drawLine(QPointF(-1,dy),QPointF(2,dy))
        p.restore()
    p.restore()


def midnightrun(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Neon couriers carry documents between two illuminated garages.

    Each car, its lights, and its trail disappear together at its route wrap.
    Wheel spokes complete eight full turns; the road itself stays still.
    """
    p.save(); mid=box.center(); left=box.left()+31; right=box.right()-31
    pink=QColor.fromRgbF(accent.blueF(),accent.redF(),accent.greenF())
    ink=QColor('#d7f6ff' if surface.lightnessF()<.5 else '#1b3046')
    road=mid.y()+20
    p.setPen(QPen(alpha(accent,120),1));p.drawLine(QPointF(left,road-1),QPointF(right,road-1))
    p.setPen(QPen(alpha(pink,120),1));p.drawLine(QPointF(left,road+6),QPointF(right,road+6))
    p.setPen(QPen(alpha(ink,65),1))
    for x in range(int(left),int(right-4),17):p.drawLine(QPointF(x,road+3),QPointF(x+6,road+3))
    for x,zipped in ((left,extracting),(right,archive)):
        case=QRectF(x-22,mid.y()-25,44,48)
        p.setBrush(surface);p.setPen(QPen(accent,1.2));p.drawRoundedRect(case,4,4)
        p.setPen(QPen(pink,2));p.drawLine(case.topLeft()+QPointF(5,5),case.topRight()+QPointF(-5,5))
        p.setPen(QPen(alpha(ink,95),.8))
        for y in range(-13,18,6):p.drawLine(QPointF(x-16,mid.y()+y),QPointF(x+16,mid.y()+y))
        p.save();p.translate(x,mid.y()+2);p.scale(.85,.85)
        paper(p,accent,technical=True)
        if zipped:
            p.setPen(QPen(pink,1.5))
            for y in range(-6,9,4):p.drawLine(QPointF(-1,y),QPointF(2,y))
        p.restore()
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    start,end=left+27,right-27
    for index in range(count):
        t=(phase+index/count)%1
        fade=min(1.,t/.12,(1-t)/.12);fade=fade*fade*(3-2*fade)
        travel=1-t if extracting else t
        x=start+(end-start)*travel
        direction=-1 if extracting else 1
        p.save();p.setOpacity(p.opacity()*fade)
        if trails:
            for n in range(1,5):
                p.setPen(QPen(alpha(pink,70/n),1.5))
                dx=-direction*(14+n*5)
                p.drawLine(QPointF(x+dx,mid.y()+14),QPointF(x+dx-direction*3,mid.y()+14))
        if glow:
            halo=QRadialGradient(QPointF(x,road),23)
            halo.setColorAt(0,alpha(pink,glow));halo.setColorAt(1,alpha(accent,0))
            p.setBrush(halo);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(x,road),23,9)
        p.translate(x,mid.y());p.scale(direction,1)
        body=QPainterPath(QPointF(-17,14));body.lineTo(-16,7);body.lineTo(-9,5)
        body.lineTo(-5,-3);body.lineTo(7,-3);body.lineTo(12,5);body.lineTo(18,7)
        body.lineTo(18,14);body.closeSubpath()
        p.setBrush(surface);p.setPen(QPen(ink,1));p.drawPath(body)
        p.setPen(QPen(accent,1.4));p.drawLine(QPointF(-8,5),QPointF(11,5))
        p.setPen(QPen(pink,1.6));p.drawLine(QPointF(-14,13),QPointF(13,13))
        p.setPen(QPen(accent,2));p.drawLine(QPointF(14,8),QPointF(18,8))
        p.setPen(QPen(pink,2));p.drawLine(QPointF(-17,8),QPointF(-14,8))
        p.save();p.translate(0,-8);p.scale(.58,.58);paper(p,accent,technical=True)
        if archive or extracting:
            p.setPen(QPen(pink,1.7))
            for y in range(-6,9,4):p.drawLine(QPointF(-1,y),QPointF(2,y))
        p.restore()
        for dx in (-10,11):
            center=QPointF(dx,16)
            p.setBrush(surface);p.setPen(QPen(ink,1.2));p.drawEllipse(center,3,3)
            angle=travel*math.tau*8
            spoke=QPointF(math.cos(angle)*2.1,math.sin(angle)*2.1)
            p.drawLine(center-spoke,center+spoke)
        p.restore()
    p.restore()


def platform95(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Brass parcel trolleys roll between two classic filing cabinets.

    Each trolley and its entire trail fade together at its own wrap point.
    Wheel rotation makes eight whole turns per route, including reverse travel.
    """
    p.save(); mid=box.center(); left=box.left()+31; right=box.right()-31
    ink=QColor('#f5ecda' if surface.lightnessF()<.5 else '#392619')
    rail_y=mid.y()+19
    p.setPen(QPen(alpha(ink,65),1))
    for y in (rail_y,rail_y+4):p.drawLine(QPointF(left,y),QPointF(right,y))
    for x in range(int(left),int(right),13):p.drawLine(QPointF(x,rail_y),QPointF(x+2,rail_y+4))
    for x,zipped in ((left,extracting),(right,archive)):
        case=QRectF(x-20,mid.y()-25,40,51)
        p.setBrush(surface);p.setPen(QPen(ink,1.2));p.drawRect(case)
        p.setPen(QPen(alpha(ink,95),1));p.drawLine(case.topLeft()+QPointF(2,2),case.topRight()+QPointF(-2,2))
        for y in (-19,1):
            drawer=QRectF(x-15,mid.y()+y,30,17)
            p.setBrush(alpha(accent,38));p.setPen(QPen(alpha(ink,155),.8));p.drawRect(drawer)
            p.setPen(QPen(accent,2));p.drawLine(QPointF(x-4,drawer.center().y()),QPointF(x+4,drawer.center().y()))
        if zipped:
            p.setPen(QPen(accent,2))
            for y in range(-19,20,5):p.drawLine(QPointF(x+11,mid.y()+y),QPointF(x+15,mid.y()+y))
    if result:
        if result=='done':success(p,mid,accent)
        p.restore();return
    start,end=left+26,right-26
    for index in range(count):
        t=(phase+index/count)%1
        visibility=min(1.,t/.12,(1-t)/.12)
        visibility=visibility*visibility*(3-2*visibility)
        travel=1-t if extracting else t
        x=start+(end-start)*travel
        p.save();p.setOpacity(p.opacity()*visibility)
        if trails:
            direction=1 if extracting else -1
            for n in range(1,5):
                p.setPen(QPen(alpha(accent,55/n),1.4))
                dx=direction*n*6
                p.drawLine(QPointF(x+dx,mid.y()+6),QPointF(x+dx+direction*3,mid.y()+6))
        if glow:
            halo=QRadialGradient(QPointF(x,mid.y()+9),18)
            halo.setColorAt(0,alpha(accent,glow*.8));halo.setColorAt(1,alpha(accent,0))
            p.setBrush(halo);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(x,mid.y()+9),18,12)
        # A folder sits on the luggage cart; archive jobs carry a tied parcel.
        p.setPen(QPen(ink,1));p.setBrush(accent)
        cargo=QPainterPath();cargo.moveTo(x-10,mid.y()+9);cargo.lineTo(x-10,mid.y()-10)
        cargo.lineTo(x-3,mid.y()-10);cargo.lineTo(x,mid.y()-6);cargo.lineTo(x+10,mid.y()-6)
        cargo.lineTo(x+10,mid.y()+9);cargo.closeSubpath();p.drawPath(cargo)
        p.setPen(QPen(accent.lighter(170),1));p.drawLine(QPointF(x-8,mid.y()-3),QPointF(x+8,mid.y()-3))
        if archive or extracting:
            p.setPen(QPen(ink,1));p.drawLine(QPointF(x,mid.y()-6),QPointF(x,mid.y()+9))
            p.drawLine(QPointF(x-10,mid.y()+2),QPointF(x+10,mid.y()+2))
        p.setPen(QPen(ink,1.6));p.drawLine(QPointF(x-13,mid.y()+11),QPointF(x+13,mid.y()+11))
        p.drawLine(QPointF(x-13,mid.y()+11),QPointF(x-13,mid.y()-5))
        p.drawLine(QPointF(x-13,mid.y()-5),QPointF(x-17,mid.y()-5))
        for dx in (-8,8):
            center=QPointF(x+dx,rail_y-3)
            p.setBrush(surface);p.setPen(QPen(ink,1.1));p.drawEllipse(center,3,3)
            angle=travel*math.tau*8
            spoke=QPointF(math.cos(angle)*2.3,math.sin(angle)*2.3)
            p.drawLine(center-spoke,center+spoke)
        p.restore()
    p.restore()


def mycelium(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Documents drift like spores between caps; every wrap fades fully out.

    The clock supplies one complete cycle. Opacity covers the document AND its
    glow/trail; secondary cap breathing uses one whole periodic turn too.
    """
    from mycelium import mushroom
    p.save();mid=box.center();left=box.left()+38;right=box.right()-38
    ivory=QColor('#f2dfc5' if surface.lightnessF()<.5 else '#72546f')
    p.setBrush(Qt.BrushStyle.NoBrush)
    root=QPainterPath(QPointF(left,mid.y()+23))
    root.cubicTo(left+50,mid.y()+34,right-50,mid.y()+30,right,mid.y()+23)
    p.setPen(QPen(alpha(ivory,85),1));p.drawPath(root)
    for x in range(int(left+18),int(right-12),29):
        branch=QPainterPath(QPointF(x,mid.y()+28));branch.quadTo(x+5,mid.y()+21,x+13,mid.y()+20)
        p.setPen(QPen(alpha(ivory,45),.7));p.drawPath(branch)
    for x,zipped in ((left,extracting),(right,archive)):
        halo=QRadialGradient(QPointF(x,mid.y()),32)
        halo.setColorAt(0,alpha(accent,glow*(1.1+.2*math.sin(phase*math.tau))))
        halo.setColorAt(1,alpha(accent,0));p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo)
        p.drawEllipse(QPointF(x,mid.y()),33,31)
        mushroom(p,x,mid.y()+3,1.1,accent,ivory)
        if zipped:
            p.setPen(QPen(accent.darker(170),1.4))
            for y in range(8,22,4):p.drawLine(QPointF(x-1,mid.y()+y),QPointF(x+2,mid.y()+y))
    if result=='done':
        success(p,mid,accent);p.restore();return
    start,end=(right-17,left+17) if extracting else (left+17,right-17)
    def location(t):return QPointF(start+(end-start)*t,mid.y()-9-15*math.sin(t*math.pi))
    for i in range(max(1,count)):
        t=(phase+i/max(1,count))%1
        fade=min(1,t/.16,(1-t)/.16);fade=fade*fade*(3-2*fade)
        p.save();p.setOpacity(p.opacity()*fade)
        spot=location(t)
        if trails:
            for j in range(1,6):
                trail=location(max(0,t-j*.018))
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(alpha(accent,(65-j*9)*fade))
                p.drawEllipse(trail,2.7-j*.3,2.7-j*.3)
        halo=QRadialGradient(spot,15);halo.setColorAt(0,alpha(accent,glow*1.8));halo.setColorAt(1,alpha(accent,0))
        p.setBrush(halo);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(spot,15,15)
        p.translate(spot);p.rotate(8*math.sin(t*math.tau+i))
        p.scale(.55,.55);paper(p,accent);p.restore()
    p.restore()


def atomicafterglow(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """A closed phosphor orbit transports documents between instrument bays.

    All motion uses whole turns of the supplied phase. Packet trails follow
    the same closed ellipse, including when an individual packet wraps.
    """
    p.save()
    center = box.center()
    rx, ry = max(18., box.width()/2-77), min(23., box.height()/2-12)
    brass = QColor('#d3cba2' if surface.lightnessF() < .5 else '#686c3d')
    p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(alpha(brass, 80), 1))
    orbit = QRectF(center.x()-rx, center.y()-ry, 2*rx, 2*ry)
    p.drawEllipse(orbit)
    p.setPen(QPen(alpha(accent, 35), 3)); p.drawEllipse(orbit.adjusted(-3, -3, 3, 3))
    for x, zipped in ((box.left()+31, extracting), (box.right()-31, archive)):
        bay = QRectF(x-23, center.y()-27, 46, 54)
        body = QLinearGradient(bay.topLeft(), bay.bottomLeft())
        body.setColorAt(0, surface.lighter(125)); body.setColorAt(.4, surface); body.setColorAt(1, surface.darker(125))
        p.setBrush(body); p.setPen(QPen(brass, 1)); p.drawRoundedRect(bay, 3, 3)
        for dx in (-18, 18):
            for dy in (-22, 22):
                p.setBrush(brass); p.drawEllipse(QPointF(x+dx, center.y()+dy), 1, 1)
        folder(p, QPointF(x, center.y()-1), accent, surface, zipped, True)
        p.setPen(QPen(accent, 2)); p.drawLine(QPointF(x-13, center.y()+22), QPointF(x+13, center.y()+22))
    # Stationary atom with a softly breathing core; sin(tau*phase) closes.
    p.save(); p.translate(center); p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(alpha(brass, 100), .8))
    for angle in (0, 60, 120):
        p.save(); p.rotate(angle); p.drawEllipse(QRectF(-16, -6, 32, 12)); p.restore()
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(alpha(accent, 170+35*math.sin(phase*math.tau)))
    p.drawEllipse(QPointF(), 3, 3); p.restore()
    if result == 'done':
        p.fillRect(QRectF(center.x()-18, center.y()-13, 36, 26), surface)
        success(p, center, accent)
    elif not result:
        for i in range(count):
            t = (phase+i/count) % 1
            def point(turn):
                angle = turn*math.tau
                return center+QPointF(rx*math.cos(angle), ry*math.sin(angle))
            if trails:
                for j in range(1, 7):
                    p.setPen(Qt.PenStyle.NoPen); p.setBrush(alpha(accent, 85*(1-j/7)))
                    p.drawEllipse(point(t-j*.012), 2.4, 2.4)
            pos = point(t)
            p.save(); p.translate(pos)
            if glow:
                bloom = QRadialGradient(QPointF(), 18)
                bloom.setColorAt(0, alpha(accent, glow)); bloom.setColorAt(1, alpha(accent, 0))
                p.setBrush(bloom); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(QPointF(), 18, 18)
            p.scale(.67, .67); p.rotate(8*math.sin(t*math.tau))
            paper(p, accent, technical=True); p.restore()
    p.restore()


def modern(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    left = QPointF(box.left()+38, box.center().y())
    right = QPointF(box.right()-38, box.center().y())
    start, end = left+QPointF(36, 0), right-QPointF(36, 0)
    line = QPainterPath(start); line.cubicTo(start+QPointF(50, -9), end-QPointF(50, -9), end)
    p.setPen(QPen(alpha(accent, 30), 2, Qt.PenStyle.DotLine)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(line)
    for center in (left, right):
        bloom = QRadialGradient(center, 42)
        bloom.setColorAt(0, alpha(accent, glow*.65)); bloom.setColorAt(1, alpha(accent, 0))
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(bloom); p.drawEllipse(center, 42, 30)
    folder(p, left, accent, surface, extracting)
    folder(p, right, accent, surface, archive)
    if result == 'done': success(p, box.center(), accent); return
    if result: return
    for i in range(count):
        t = (phase+i/count) % 1
        point = line.pointAtPercent(t)
        p.save(); p.setOpacity(min(1, t*8, (1-t)*8)); p.translate(point)
        if trails:
            for offset in (12, 6):
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(alpha(accent, 24 if offset == 6 else 12))
                p.drawRoundedRect(QRectF(-8-offset, -10+offset*.15, 16, 20), 4, 4)
        p.rotate(math.sin(t*math.pi*2)*7)
        paper(p, accent); p.restore()


def tidalglass(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Pages drift along an illuminated current between two glass folders."""
    p.save()
    left, right=QPointF(box.left()+38,box.center().y()),QPointF(box.right()-38,box.center().y())
    for offset in (-7,7):
        wave=QPainterPath(left+QPointF(31,offset))
        wave.cubicTo(QPointF(box.center().x()-40,left.y()+offset-14),
                     QPointF(box.center().x()+40,right.y()+offset+14),right+QPointF(-31,offset))
        p.setPen(QPen(alpha(accent,28),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(wave)
    modern(p,box,accent,surface,phase,count,trails,glow,archive,extracting,result)
    if not result:
        for index in range(count+2):
            t=(phase*.7+index/(count+2))%1
            center=QPointF(left.x()+48+t*(right.x()-left.x()-96),left.y()+12*math.sin(t*math.pi*2))
            radius=2+(index%3)*.7
            p.setPen(QPen(alpha(accent,80),.7));p.setBrush(alpha(surface,130));p.drawEllipse(center,radius,radius)
    p.restore()


def porcelainink(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Folded sheets follow a brushstroke between two outlined document trays."""
    p.save()
    left,right=QPointF(box.left()+32,box.center().y()),QPointF(box.right()-32,box.center().y())
    ink=QColor('#292521' if surface.lightness()>128 else '#e8dfd1')
    start,end=left+QPointF(30,0),right-QPointF(30,0)
    route=QPainterPath(start);route.cubicTo(start+QPointF(40,-9),end-QPointF(40,-9),end)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(alpha(ink,35),1));p.drawPath(route)
    for center,zipped in ((left,extracting),(right,archive)):
        p.save();p.translate(center)
        tray=QPainterPath();tray.moveTo(-21,14);tray.lineTo(-21,-12)
        tray.lineTo(-5,-12);tray.lineTo(0,-7);tray.lineTo(21,-7);tray.lineTo(21,14);tray.closeSubpath()
        p.setBrush(surface);p.setPen(QPen(ink,1.2));p.drawPath(tray)
        p.setPen(QPen(accent,2));p.drawLine(QPointF(-17,9),QPointF(17,9))
        if zipped:
            p.setPen(QPen(ink,1.5))
            for y in range(-4,8,4):p.drawLine(QPointF(-2,y),QPointF(2,y))
        p.restore()
    if result=='done':success(p,box.center(),accent)
    elif not result:
        for index in range(count):
            t=(phase+index/count)%1
            p.save();p.setOpacity(min(1,t*8,(1-t)*8));p.translate(route.pointAtPercent(t))
            if trails:
                p.setPen(QPen(alpha(ink,45),.7));p.drawLine(QPointF(-19,0),QPointF(-11,0))
            p.rotate(math.sin(t*math.pi)*-5)
            page=QPainterPath();page.moveTo(-7,-10);page.lineTo(2,-10);page.lineTo(8,-4);page.lineTo(8,10);page.lineTo(-7,10);page.closeSubpath()
            p.setBrush(surface);p.setPen(QPen(ink,1));p.drawPath(page)
            p.drawLine(QPointF(2,-10),QPointF(2,-4));p.drawLine(QPointF(2,-4),QPointF(8,-4))
            for y in (-1,3):p.drawLine(QPointF(-4,y),QPointF(4,y))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(accent);p.drawRect(QRectF(1,5,4,3))
            p.restore()
    p.restore()


def shadowedge(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Sealed dispatches cross a silver cutting arc in a quiet rain of sparks."""
    left=QPointF(box.left()+32,box.center().y());right=QPointF(box.right()-32,box.center().y())
    start,end=left+QPointF(35,0),right-QPointF(35,0)
    silver=QColor('#c9cfd8') if surface.lightnessF()<.5 else QColor('#515b69')
    p.setPen(QPen(alpha(silver,45),1));p.drawLine(start,end)
    folder(p,left,silver,surface,extracting,True);folder(p,right,silver,surface,archive,True)
    if result=='done':success(p,box.center(),accent);return
    if result:return
    center=box.center()
    arc=QPainterPath(center+QPointF(-15,22))
    arc.cubicTo(center+QPointF(19,8),center+QPointF(27,-8),center+QPointF(14,-24))
    p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(alpha(accent,75),3));p.drawPath(arc)
    p.setPen(QPen(alpha(silver,210),1));p.drawPath(arc)
    for i in range(count):
        t=(phase+i/count)%1
        pos=start+(end-start)*t+QPointF(0,-math.sin(t*math.pi)*5)
        p.save();p.setOpacity(min(1,t*8,(1-t)*8));p.translate(pos)
        if trails:
            for dy,length in ((-7,22),(0,32),(7,17)):
                p.setPen(QPen(alpha(accent,85 if dy==0 else 35),1))
                p.drawLine(QPointF(-length,dy),QPointF(-10,dy))
        p.rotate(-16+math.sin(t*math.pi)*25)
        p.setPen(QPen(silver,1));p.setBrush(surface)
        p.drawRect(QRectF(-9,-7,18,14))
        p.drawLine(QPointF(-9,-7),QPointF(0,1));p.drawLine(QPointF(9,-7),QPointF(0,1))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(accent);p.drawRect(QRectF(-2,-1,4,4))
        p.restore()
    if glow:
        glint=QPointF(center.x()+8,center.y()-4)
        shine=QRadialGradient(glint,12);shine.setColorAt(0,alpha(silver,glow));shine.setColorAt(1,alpha(silver,0))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(shine);p.drawEllipse(glint,12,12)


def candycloud(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Cloud couriers float envelopes along a satin ribbon between soft docks."""
    p.save()
    left,right=QPointF(box.left()+35,box.center().y()),QPointF(box.right()-35,box.center().y())
    pearl=accent.lighter(155)
    route=QPainterPath(left+QPointF(30,0))
    route.cubicTo(left+QPointF(75,-28),right-QPointF(75,-18),right-QPointF(30,0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    ribbon=QLinearGradient(left,right);ribbon.setColorAt(0,alpha(accent,75));ribbon.setColorAt(.5,alpha(pearl,110));ribbon.setColorAt(1,alpha(accent,75))
    p.setPen(QPen(ribbon,6,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawPath(route)
    p.setPen(QPen(alpha(pearl,140),1));p.drawPath(route)
    for center,zipped in ((left,extracting),(right,archive)):
        p.setPen(Qt.PenStyle.NoPen)
        for dx,dy,radius in ((-15,11,14),(0,7,19),(16,12,13)):
            p.setBrush(alpha(accent,65));p.drawEllipse(center+QPointF(dx,dy),radius,radius*.6)
        folder(p,center-QPointF(0,4),accent,surface,zipped)
    if result=='done':success(p,box.center(),accent)
    elif not result:
        for index in range(count):
            t=(phase+index/count)%1
            point=route.pointAtPercent(t)+QPointF(0,math.sin(t*math.tau+index)*3)
            p.save();p.setOpacity(min(1,t*8,(1-t)*8));p.translate(point)
            if glow:
                light=QRadialGradient(QPointF(0,-7),22);light.setColorAt(0,alpha(accent,glow));light.setColorAt(1,alpha(accent,0))
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(light);p.drawEllipse(QPointF(0,-7),22,22)
            # A rounded envelope is suspended from a tiny three-lobed cloud.
            p.setPen(QPen(alpha(pearl,130),.8))
            p.drawLine(QPointF(-6,-7),QPointF(-5,3));p.drawLine(QPointF(6,-7),QPointF(5,3))
            p.setPen(Qt.PenStyle.NoPen)
            for dx,dy,radius in ((-6,-10,5),(0,-13,6),(6,-10,5)):
                fill=QLinearGradient(0,-19,0,-5);fill.setColorAt(0,pearl);fill.setColorAt(1,accent)
                p.setBrush(fill);p.drawEllipse(QPointF(dx,dy),radius,radius)
            p.setBrush(surface);p.setPen(QPen(accent,1.1));p.drawRoundedRect(QRectF(-9,2,18,13),4,4)
            p.drawLine(QPointF(-8,4),QPointF(0,10));p.drawLine(QPointF(0,10),QPointF(8,4))
            if trails:
                p.setPen(QPen(alpha(pearl,160),1))
                star=QPointF(-17,4+math.sin(t*math.tau)*4)
                p.drawLine(star-QPointF(2,0),star+QPointF(2,0));p.drawLine(star-QPointF(0,3),star+QPointF(0,3))
            p.restore()
    p.restore()


def obsidianforge(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Documents travel as hot metal plates through a pair of basalt presses."""
    p.save()
    left,right=QPointF(box.left()+31,box.center().y()),QPointF(box.right()-31,box.center().y())
    start,end=left.x()+29,right.x()-29
    p.setBrush(Qt.BrushStyle.NoBrush)
    for offset in (-14,14):
        p.setPen(QPen(alpha(accent,55),1));p.drawLine(QPointF(start,left.y()+offset),QPointF(end,right.y()+offset))
    for center,zipped in ((left,extracting),(right,archive)):
        p.save();p.translate(center)
        mold=QPainterPath();mold.moveTo(-23,-19);mold.lineTo(17,-19);mold.lineTo(23,-13)
        mold.lineTo(23,19);mold.lineTo(-17,19);mold.lineTo(-23,13);mold.closeSubpath()
        p.setBrush(surface);p.setPen(QPen(alpha(accent,130),1));p.drawPath(mold)
        p.setPen(QPen(accent,2));p.drawLine(QPointF(-18,14),QPointF(18,14))
        p.setPen(QPen(accent.lighter(145),1));p.drawLine(QPointF(-12,-10),QPointF(12,-10))
        if zipped:
            for y in (-5,0,5):p.drawLine(QPointF(-3,y),QPointF(3,y))
        else:
            p.drawLine(QPointF(-12,-10),QPointF(-12,7));p.drawLine(QPointF(12,-10),QPointF(12,7))
        p.restore()
    if result=='done':success(p,box.center(),accent)
    elif not result:
        for index in range(count):
            t=(phase+index/count)%1;x=start+(end-start)*t;y=left.y()
            p.save();p.setOpacity(min(1,t*8,(1-t)*8))
            if glow:
                heat=QRadialGradient(QPointF(x,y),24);heat.setColorAt(0,alpha(accent,glow*1.4));heat.setColorAt(1,alpha(accent,0))
                p.setBrush(heat);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(x,y),24,20)
            if trails:
                for spark in range(3):
                    age=(phase*2+index*.23+spark*.3)%1
                    ember=QPointF(x-age*15,y-7-age*14)
                    p.setPen(QPen(alpha(accent.lighter(150),210*(1-age)),1.3))
                    p.drawLine(ember,ember+QPointF(2,3))
            p.translate(x,y)
            page=QPainterPath();page.moveTo(-7,-10);page.lineTo(2,-10);page.lineTo(8,-4);page.lineTo(8,10);page.lineTo(-7,10);page.closeSubpath()
            fill=QLinearGradient(0,-10,0,10);fill.setColorAt(0,accent.lighter(135));fill.setColorAt(1,accent.darker(170))
            p.setBrush(fill);p.setPen(QPen(accent.lighter(170),1));p.drawPath(page)
            p.setPen(QPen(surface,1));p.drawLine(QPointF(-4,0),QPointF(4,0));p.drawLine(QPointF(-4,4),QPointF(2,4))
            p.restore()
    p.restore()


def breakpoint(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    left, right = QPointF(box.left()+36, box.center().y()), QPointF(box.right()-36, box.center().y())
    start, end = left.x()+38, right.x()-38
    p.setPen(QPen(alpha(accent, 20), 1))
    for row in (-16, 0, 16):
        p.drawLine(QPointF(start, left.y()+row), QPointF(end, left.y()+row))
    for x in range(round(start), round(end), 16):
        p.drawLine(QPointF(x, left.y()-20), QPointF(x, left.y()+20))
    p.setPen(QPen(alpha(accent, 95), 1))
    for row in (-11, 11):
        p.drawLine(QPointF(start, left.y()+row), QPointF(end, left.y()+row))
    folder(p, left, accent, surface, extracting, True)
    folder(p, right, accent, surface, archive, True)
    p.setPen(QPen(accent, 2))
    for point in (left, right):
        p.drawLine(point+QPointF(-28, -16), point+QPointF(-28, -23))
        p.drawLine(point+QPointF(-28, -23), point+QPointF(-18, -23))
    if result == 'done': success(p, box.center(), accent); return
    if result: return
    for i in range(count):
        t = (phase+i/count) % 1
        x = start+(end-start)*t
        p.save(); p.setOpacity(min(1, t*9, (1-t)*9))
        if glow:
            bloom = QRadialGradient(QPointF(x, left.y()), 24)
            bloom.setColorAt(0, alpha(accent, glow)); bloom.setColorAt(1, alpha(accent, 0))
            p.setBrush(bloom); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(QPointF(x, left.y()), 24, 20)
        if trails:
            for offset in range(4, 0, -1):
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(alpha(accent, 55-offset*10))
                p.drawRect(QRectF(x-10-offset*6, left.y()-5, 3, 10))
        p.translate(x, left.y()); paper(p, accent, technical=True); p.restore()


def binaryknife(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Documents follow angular control-flow traces through a scanning gate."""
    left, right = QPointF(box.left()+32, box.center().y()), QPointF(box.right()-32, box.center().y())
    start, end = left.x()+32, right.x()-32
    center = box.center()
    routes = []
    for offset in (-12, 12):
        route = QPainterPath(QPointF(start, left.y()))
        route.lineTo(start+18, left.y()); route.lineTo(start+30, left.y()+offset)
        route.lineTo(end-30, left.y()+offset); route.lineTo(end-18, left.y()); route.lineTo(end, left.y())
        p.setPen(QPen(alpha(accent, 60), 1)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(route)
        routes.append(route)
    folder(p, left, accent, surface, extracting, True)
    folder(p, right, accent, surface, archive, True)
    if result == 'done': success(p, center, accent); return
    if result: return
    scan = center.x()+math.sin(phase*math.tau)*8
    beam = QLinearGradient(scan-9, 0, scan+9, 0)
    beam.setColorAt(0, alpha(accent, 0)); beam.setColorAt(.5, alpha(accent, glow*1.5)); beam.setColorAt(1, alpha(accent, 0))
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(beam)
    p.drawRect(QRectF(scan-9, center.y()-21, 18, 42))
    p.setPen(QPen(alpha(accent.lighter(150), 170), 1))
    p.drawLine(QPointF(scan, center.y()-19), QPointF(scan, center.y()+19))
    for index in range(count):
        t = (phase+index/count) % 1
        route = routes[index%2]
        point = route.pointAtPercent(t)
        p.save(); p.setOpacity(min(1, t*8, (1-t)*8))
        if trails:
            for distance in (0.045, 0.09, 0.135):
                trail = route.pointAtPercent(max(0, t-distance))
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(alpha(accent, 80-distance*400))
                p.drawRect(QRectF(trail.x()-2, trail.y()-2, 4, 4))
        p.translate(point); p.scale(.78, .78); paper(p, accent.lighter(115), technical=True); p.restore()
    p.setBrush(accent.lighter(150)); p.setPen(Qt.PenStyle.NoPen)
    for point in (QPointF(start, center.y()), QPointF(end, center.y())):
        p.drawRect(QRectF(point.x()-2, point.y()-2, 4, 4))


def gildedhollow(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Little brass minecarts carry documents along a lantern-lit rail."""
    p.save()
    left,right=QPointF(box.left()+32,box.center().y()),QPointF(box.right()-32,box.center().y())
    start,end=left.x()+33,right.x()-33
    p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(alpha(accent,60),1))
    for offset in (10,14):p.drawLine(QPointF(start,left.y()+offset),QPointF(end,left.y()+offset))
    for x in range(round(start),round(end),14):p.drawLine(QPointF(x,left.y()+9),QPointF(x+2,left.y()+16))
    folder(p,left,accent,surface,extracting,True);folder(p,right,accent,surface,archive,True)
    if result=='done':success(p,box.center(),accent)
    elif not result:
        for index in range(count):
            t=(phase+index/count)%1;point=QPointF(start+(end-start)*t,left.y())
            p.save();p.translate(point);p.setOpacity(min(1,t*8,(1-t)*8))
            if glow:
                light=QRadialGradient(QPointF(0,-5),22);light.setColorAt(0,alpha(accent,glow*1.4));light.setColorAt(1,alpha(accent,0))
                p.setBrush(light);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(0,-5),22,22)
            fill=QLinearGradient(0,-11,0,8);fill.setColorAt(0,accent.lighter(160));fill.setColorAt(.25,accent);fill.setColorAt(1,accent.darker(250))
            p.setPen(QPen(accent.lighter(130),.8));p.setBrush(fill)
            cart=QPainterPath(QPointF(-10,-5));cart.lineTo(10,-5);cart.lineTo(7,7);cart.lineTo(-7,7);cart.closeSubpath();p.drawPath(cart)
            p.setBrush(surface);p.drawEllipse(QPointF(-6,10),2.5,2.5);p.drawEllipse(QPointF(6,10),2.5,2.5)
            p.setBrush(accent.lighter(140));p.drawRoundedRect(QRectF(-5,-14,10,9),1,1)
            p.setPen(QPen(surface,.8));p.drawLine(QPointF(-3,-11),QPointF(2,-11));p.drawLine(QPointF(-3,-8),QPointF(1,-8))
            if trails:
                spark=QPointF(-12,-11-4*math.sin(t*math.tau));p.setPen(QPen(alpha(accent.lighter(170),170),1))
                p.drawLine(spark-QPointF(2,0),spark+QPointF(2,0));p.drawLine(spark-QPointF(0,2),spark+QPointF(0,2))
            p.restore()
    p.restore()


def hollowgrove(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Leaf letters drift between folders along a gently curving branch."""
    left=QPointF(box.left()+32,box.center().y());right=QPointF(box.right()-32,box.center().y())
    folder(p,left,accent,surface,extracting,True);folder(p,right,accent,surface,archive,True)
    if result=='done':success(p,box.center(),accent);return
    if result:return
    route=QPainterPath(left+QPointF(34,0));route.cubicTo(box.center()+QPointF(-35,-16),box.center()+QPointF(35,16),right-QPointF(34,0))
    p.setPen(QPen(alpha(accent,55),1));p.drawPath(route)
    for index in range(count):
        t=(phase+index/count)%1
        p.save();p.translate(route.pointAtPercent(t));p.rotate(math.sin(t*math.tau)*18-12)
        p.setOpacity(min(1,t*9,(1-t)*9));leaf=QPainterPath(QPointF(-9,5));leaf.cubicTo(-10,-8,5,-11,10,-7);leaf.cubicTo(12,5,-1,12,-9,5)
        p.setBrush(alpha(accent,100));p.setPen(QPen(accent,1));p.drawPath(leaf);p.drawLine(QPointF(-8,6),QPointF(8,-6))
        if trails:
            p.setPen(QPen(alpha(accent,70),1));p.drawLine(QPointF(-17,6),QPointF(-23,6))
        p.restore()


def hyperfusionblue(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c=QColor(accent);base=QColor(surface);ink=QColor('#d7edfa')
    y=box.center().y();left=box.left()+22;right=box.right()-22
    rail=QLinearGradient(left,y-5,left,y+5);rail.setColorAt(0,ink);rail.setColorAt(.25,base);rail.setColorAt(1,c)
    p.setPen(Qt.PenStyle.NoPen);p.setBrush(rail);p.drawRoundedRect(QRectF(left,y-4,right-left,8),4,4)
    for x in (left,right):
        bay=QLinearGradient(x-12,y-20,x+12,y+20);bay.setColorAt(0,ink);bay.setColorAt(.12,c);bay.setColorAt(.5,base);bay.setColorAt(1,c.darker(160))
        p.setBrush(bay);p.setPen(QPen(ink,1));p.drawRoundedRect(QRectF(x-13,y-21,26,42),5,5)
        p.setPen(QPen(c,2));p.drawLine(QPointF(x-7,y+15),QPointF(x+7,y+15))
    for i in range(max(1,count)):
        t=(phase+i/max(1,count))%1.;x=left+20+t*max(1,right-left-40)
        if extracting:x=right-20-t*max(1,right-left-40)
        p.save();p.setOpacity(min(1,t*10,(1-t)*10))
        if trails:
            tail=QColor(c);tail.setAlpha(55);p.setPen(QPen(tail,3));p.drawLine(QPointF(x-14,y),QPointF(x,y))
        p.setBrush(c);p.setPen(QPen(ink,1));p.drawRoundedRect(QRectF(x-5,y-7,10,14),2,2)
        p.setPen(QPen(ink,.6));p.drawLine(QPointF(x-2,y-3),QPointF(x+2,y-3))
        p.restore()
    p.restore()


def blackwood(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Sealed document boats cross a quiet cove between two brass beacons."""
    p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing)
    left=box.left()+25;right=box.right()-25;y=box.center().y()+4
    brass=QColor(accent).lighter(145);base=QColor(surface)
    for row in (10,15):
        wave=QPainterPath();wave.moveTo(left,y+row)
        for x in range(int(left),int(right)+1,4):wave.lineTo(x,y+row+math.sin(x*.08-phase*math.tau)*1.7)
        p.setPen(QPen(alpha(accent,65),.8));p.drawPath(wave)
    for x in (left,right):
        tower=QPainterPath();tower.moveTo(x-7,y+10);tower.lineTo(x-4,y-21);tower.lineTo(x+4,y-21);tower.lineTo(x+7,y+10);tower.closeSubpath()
        p.setBrush(base);p.setPen(QPen(brass,1));p.drawPath(tower)
        p.setBrush(brass);p.drawRect(QRectF(x-4,y-23,8,7));p.drawLine(QPointF(x-7,y-25),QPointF(x+7,y-25))
        if glow:
            beam=QPainterPath(QPointF(x,y-20));beam.lineTo(x+(25 if x==left else -25),y-29);beam.lineTo(x+(25 if x==left else -25),y-16);beam.closeSubpath()
            p.fillPath(beam,alpha(brass,18+int(12*math.sin(phase*math.tau))))
    if result=='done':success(p,box.center(),accent);p.restore();return
    if result:p.restore();return
    for index in range(max(1,count)):
        t=(phase+index/max(1,count))%1
        x=left+20+t*max(1,right-left-40)
        if extracting:x=right-20-t*max(1,right-left-40)
        p.save();p.translate(x,y+math.sin((t+phase)*math.tau)*1.3);p.setOpacity(min(1,t*10,(1-t)*10))
        p.setPen(QPen(brass,1));p.setBrush(base)
        p.drawRoundedRect(QRectF(-7,-16,14,15),1,1)
        p.drawLine(QPointF(-4,-12),QPointF(4,-12));p.drawLine(QPointF(-4,-9),QPointF(2,-9))
        hull=QPainterPath();hull.moveTo(-14,-1);hull.lineTo(14,-1);hull.lineTo(9,7);hull.lineTo(-9,7);hull.closeSubpath();p.setBrush(accent);p.drawPath(hull)
        if archive:p.setBrush(brass);p.drawRect(QRectF(-1,-16,2,15))
        if trails:p.setPen(QPen(alpha(accent,70),.8));p.drawLine(QPointF(-22,7),QPointF(-16,7))
        p.restore()
    p.restore()


def midnighttransit(p, box, accent, surface, phase, count, trails, glow, archive, extracting, result):
    """Small document carriages travel between station platforms."""
    p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing)
    left=box.left()+27;right=box.right()-27;y=box.center().y()
    ink=QColor(accent).lighter(145);base=QColor(surface)
    p.setPen(QPen(alpha(ink,95),1))
    for x in range(int(left),int(right),10):p.drawLine(QPointF(x,y+11),QPointF(x+3,y+17))
    for offset in (10,16):p.drawLine(QPointF(left,y+offset),QPointF(right,y+offset))
    for x in (left,right):
        p.setBrush(base);p.setPen(QPen(ink,1));p.drawRoundedRect(QRectF(x-10,y-22,20,39),4,4)
        p.setBrush(accent);p.drawEllipse(QPointF(x,y-13),3,3)
        p.drawLine(QPointF(x-5,y+8),QPointF(x+5,y+8))
    if result=='done':success(p,box.center(),accent);p.restore();return
    if result:p.restore();return
    for index in range(max(1,count)):
        t=(phase+index/max(1,count))%1
        x=left+23+t*max(1,right-left-46)
        if extracting:x=right-23-t*max(1,right-left-46)
        p.setOpacity(min(1,t*10,(1-t)*10))
        p.setBrush(base);p.setPen(QPen(ink,1));p.drawRoundedRect(QRectF(x-12,y-9,24,18),3,3)
        p.setBrush(accent);p.setPen(Qt.PenStyle.NoPen)
        for offset in (-7,1):p.drawRoundedRect(QRectF(x+offset,y-5,6,6),1,1)
        p.setBrush(ink)
        for offset in (-7,7):p.drawEllipse(QPointF(x+offset,y+10),2,2)
        if archive:
            p.setPen(QPen(accent,1.2));p.drawLine(QPointF(x,y-8),QPointF(x,y+8))
        if trails:
            p.setPen(QPen(alpha(accent,65),1));p.drawLine(QPointF(x-20,y+1),QPointF(x-15,y+1))
    p.restore()


def _ki_transfer(p,box,accent,surface,phase,count,trails,glow,archive,extracting,result,*,style):
    """Four 1994-inspired scenes; all moving layers vanish at their own wrap."""
    p.save();p.setClipRect(box,Qt.ClipOperation.IntersectClip)
    left,right=box.left()+28,box.right()-28;cy=box.center().y()
    pale=QColor('#eee3c8' if surface.lightnessF()<.5 else '#5a5339')
    cool=QColor('#75dcec' if surface.lightnessF()<.5 else '#22667c')
    pulse=.75+.25*math.sin(math.tau*phase)
    for x,zipped in ((left,extracting),(right,archive)):
        p.save();p.translate(x,cy);p.setPen(QPen(pale,1.3));p.setBrush(surface)
        if style=='killerinstinct':
            cabinet=QPainterPath(QPointF(-13,-27))
            for px,py in ((12,-27),(15,-20),(11,-16),(11,4),(17,9),(17,27),(-16,27),(-16,9),(-11,4),(-11,-17),(-15,-21)):cabinet.lineTo(px,py)
            cabinet.closeSubpath();p.drawPath(cabinet);p.setBrush(alpha(accent,60+60*pulse));p.drawRect(QRectF(-9,-16,18,18))
            p.setPen(QPen(accent,2));p.drawLine(QPointF(-8,-23),QPointF(8,-23))
            for i in range(6):
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(alpha(accent,90+130*(.5+.5*math.sin(math.tau*phase-i*math.tau/6))))
                p.drawEllipse(QPointF(-6+(i%3)*6,10+(i//3)*5),1.5,1.5)
        elif style=='kitemple':
            p.drawRect(QRectF(-10,-19,20,40));p.drawRect(QRectF(-15,22,30,4))
            roof=QPainterPath(QPointF(-18,-17));roof.lineTo(0,-28);roof.lineTo(18,-17);roof.closeSubpath();p.drawPath(roof)
            p.setBrush(alpha(accent,40+40*pulse));p.drawEllipse(QPointF(0,0),7,15)
            p.setPen(QPen(pale,1));p.drawLine(QPointF(-13,25),QPointF(13,25))
        elif style=='kiprimal':
            stone=QPainterPath(QPointF(-12,-26))
            for px,py in ((12,-22),(15,20),(9,27),(-12,24),(-16,-18)):stone.lineTo(px,py)
            stone.closeSubpath();p.drawPath(stone)
            p.setPen(QPen(alpha(accent,130+70*pulse),2))
            for j in range(3):p.drawLine(QPointF(-8+j*6,13),QPointF(-3+j*6,-12))
        else:
            color=accent if x==left else cool
            p.setPen(QPen(color,1.4));p.setBrush(alpha(color,35+35*pulse))
            form=QPainterPath(QPointF(0,-26))
            points=((-5,-12),(-9,-18),(-13,5),(-9,21),(0,26),(10,18),(13,4),(5,-10)) if x==left else ((13,-6),(9,18),(0,26),(-9,18),(-13,-6))
            for px,py in points:form.lineTo(px,py)
            form.closeSubpath();p.drawPath(form)
            p.setPen(QPen(pale,.8));p.drawLine(QPointF(0,-20),QPointF(0,21))
        if zipped:
            p.setPen(QPen(pale,1.2))
            for dy in range(-10,12,4):p.drawLine(QPointF(-2,dy),QPointF(2,dy))
        p.restore()
    if result:
        if result=='done':success(p,box.center(),accent)
        p.restore();return
    for index in range(count):
        t=(phase+index/count)%1;fade=max(0.,min(1.,t/.19,(1-t)/.19));fade=fade*fade*(3-2*fade)
        u=1-t if extracting else t;direction=-1 if extracting else 1
        x=left+23+(right-left-46)*u;y=cy
        if style=='kitemple':y-=math.sin(t*math.pi)*12
        elif style=='kiprimal':y+=math.sin(t*math.tau)*8
        elif style=='kifireice':y+=math.sin(t*math.tau)*3
        color=accent
        if style=='kifireice':color=QColor.fromRgbF(*(accent.getRgbF()[i]*(1-u)+cool.getRgbF()[i]*u for i in range(3)))
        p.save();p.setOpacity(p.opacity()*fade)
        if trails:
            beam=QLinearGradient(x-direction*34,y,x,y);beam.setColorAt(0,alpha(color,0));beam.setColorAt(1,alpha(color,140));p.setPen(QPen(beam,1.5))
            for dy in (-4,4):p.drawLine(QPointF(x-direction*33,y+dy),QPointF(x-direction*9,y+dy))
        if glow:
            halo=QRadialGradient(QPointF(x,y),20);halo.setColorAt(0,alpha(color,glow));halo.setColorAt(1,alpha(color,0));p.setBrush(halo);p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(x,y),20,20)
        p.translate(x,y);p.setPen(QPen(pale,1.2));p.setBrush(surface)
        if style=='killerinstinct':
            p.drawRoundedRect(QRectF(-9,-10,18,20),2,2);p.setPen(QPen(color,2));p.drawLine(QPointF(-5,-5),QPointF(5,-5));p.drawLine(QPointF(-5,4),QPointF(5,4))
        elif style=='kitemple':
            p.drawRect(QRectF(-8,-8,16,16));p.setBrush(pale);p.drawRoundedRect(QRectF(-10,-11,20,4),2,2);p.drawRoundedRect(QRectF(-10,7,20,4),2,2);p.setPen(QPen(color,2));p.drawLine(QPointF(-3,-3),QPointF(3,3))
        elif style=='kiprimal':
            rune=QPainterPath(QPointF(-8,-9))
            for px,py in ((7,-11),(10,6),(4,10),(-9,8)):rune.lineTo(px,py)
            rune.closeSubpath();p.drawPath(rune);p.setPen(QPen(color,1.3))
            for j in (-3,1,5):p.drawLine(QPointF(j-2,5),QPointF(j+1,-5))
        else:
            shard=QPainterPath(QPointF(0,-12))
            for px,py in ((9,-3),(6,9),(0,12),(-7,6),(-9,-3)):shard.lineTo(px,py)
            shard.closeSubpath();p.setPen(QPen(color,1.4));p.drawPath(shard);p.drawLine(QPointF(0,-9),QPointF(0,9))
        if archive or extracting:
            p.setPen(QPen(pale,1))
            for dy in (-5,-1,3):p.drawLine(QPointF(-1,dy),QPointF(1,dy))
        p.restore()
    p.restore()


from functools import partial as _partial
killerinstinct=_partial(_ki_transfer,style='killerinstinct')
kitemple=_partial(_ki_transfer,style='kitemple')
kiprimal=_partial(_ki_transfer,style='kiprimal')
kifireice=_partial(_ki_transfer,style='kifireice')
