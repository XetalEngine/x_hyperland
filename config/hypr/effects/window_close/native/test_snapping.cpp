// SPDX-License-Identifier: GPL-2.0-or-later
#include "snap_divider.hpp"
#include <cassert>
#include <limits>
using namespace SnapGeometry;
int main(){
    // Three differently positioned/scaled logical outputs; negative positions
    // and an odd width must partition without gaps or overlapping pixels.
    for(Box work:std::array<Box,3>{{{-1920,32,1920,1048},{0,36,2048,1116},{2048,-864,1707,929}}}){
        const auto a=region(work,Left),b=region(work,Right);
        assert(a.x+a.w==b.x&&a.w+b.w==work.w);
        auto first=region(work,FirstThird),middle=region(work,MiddleThird),last=region(work,LastThird);
        assert(first.x+first.w==middle.x&&middle.x+middle.w==last.x&&last.x+last.w==work.x+work.w);
        auto top=region(work,TopRight),bottom=region(work,BottomRight);
        assert(top.y+top.h==bottom.y&&top.h+bottom.h==work.h);
        auto fitted=client(a,{2,32},{2,2},{300,200},{});
        assert(fitted&&fitted->x==a.x+2&&fitted->y==work.y+32&&fitted->h==work.h-34);
        assert(!client(a,{2,32},{2,2},{20000,200},{}));
        assert(!client(a,{2,32},{2,2},{},{600,300}));
        Box monitor{work.x,work.y-32,work.w,work.h+32};
        assert(edge(monitor,work,{work.x+2,work.y+100})==Left);
        assert(edge(monitor,work,{work.x+work.w-2,work.y+work.h-4})==BottomRight);
        assert(edge(monitor,work,{work.x+work.w+1,work.y})==NoSnap);
        assert(edge(monitor,work,{work.x+work.w/2,work.y+200})==NoSnap);
        assert(edge(monitor,work,{work.x+work.w/2,monitor.y})==Maximize);
        assert(edge(monitor,work,{work.x+work.w/2,work.y+16})==Maximize);
        assert(edge(monitor,work,{work.x+work.w/2,work.y+17})==NoSnap);
        assert(edge(monitor,work,{work.x+work.w/2,monitor.y-1})==NoSnap);
        assert(edge(monitor,work,{work.x+2,monitor.y})==TopLeft);
        assert(edge(monitor,work,{work.x+work.w-2,monitor.y})==TopRight);
        assert(same(region(work,Maximize),work));
        auto panel=palette(work);auto choices=cells(panel);assert(choices.size()==9);
        for(const auto& cell:choices){
            assert(contains(panel,{cell.box.x,cell.box.y}));assert(valid(region(work,cell.zone)));
            // Moving down into the chooser still selects halves/quarters/thirds.
            assert(cell.zone!=Maximize&&cell.box.y>work.y+16);
        }
    }
    Box work{100,64,1600,900},snapped{100,64,800,900},normal{200,170,640,480};
    auto restored=restore(normal,snapped,work,{500,80});
    assert(restored.w==640&&restored.h==480&&restored.x==180&&restored.y==64);
    restored=restore(normal,snapped,work,{500,500});
    assert(restored.y>=work.y&&restored.y+restored.h<=work.y+work.h);
    restored=restore({0,0,9000,9000},snapped,work,{130,75});assert(restored.w==1600&&restored.h==900);
    assert(!valid(region({},Left)));assert(!valid(restore({},snapped,work,{})));
    assert(!client({0,0,std::numeric_limits<double>::infinity(),100},{},{},{},{}));
    assert(!client({0,0,100,100},{2,150},{2,2},{},{}));
    assert(same({0,0,500,400},{1,1,500,400}));assert(!same({0,0,500,400},{0,0,502,400}));

    // The left stack can move its horizontal seam without changing the right stack.
    const Box screen{-1920,36,1200,800};
    const ResizeTile tl{region(screen,TopLeft),{120,110},{}}, bl{region(screen,BottomLeft),{180,160},{}};
    const ResizeTile tr{region(screen,TopRight),{130,130},{}}, br{region(screen,BottomRight),{115,210},{}};
    auto request=bl.outer; setSide(request,false,false,536);
    auto resized=resizeTiles({bl,tl,tr,br},request);
    assert(resized.shared && same(resized.boxes[0],request));
    assert(same(resized.boxes[1],{-1920,36,600,500}));
    assert(same(resized.boxes[2],tr.outer) && same(resized.boxes[3],br.outer));
    // A right half touches both left quarters. Pulling either quarter moves all
    // three sides of the seam, clamped by the smallest allowed peer width.
    const ResizeTile right{region(screen,Right),{400,210},{}};
    request=tl.outer; request.w+=350;
    resized=resizeTiles({tl,right,bl},request);
    assert(resized.shared && resized.boxes[0].w==800 && resized.boxes[1].w==400 && resized.boxes[2].w==800);
    assert(side(resized.boxes[0],true,true)==side(resized.boxes[1],true,false));
    // The other app's maximum and the third column's fixed outer edge also count.
    const ResizeTile a{region(screen,FirstThird),{100,100},{450,0}}, b{region(screen,MiddleThird),{100,100},{}}, c{region(screen,LastThird),{100,100},{}};
    request=b.outer; setSide(request,true,false,b.outer.x+100);
    resized=resizeTiles({b,a,c},request);
    assert(resized.shared && resized.boxes[1].w==450 && resized.boxes[0].w==350 && same(resized.boxes[2],c.outer));
    request=tl.outer; request.w+=20; request.h-=35;
    resized=resizeTiles({tl,tr,bl,br},request);
    assert(same(resized.boxes[0],request) && resized.boxes[1].x==request.x+request.w && resized.boxes[2].y==request.y+request.h);
    assert(side(resized.boxes[1],false,true)==resized.boxes[2].y && resized.boxes[3].y==resized.boxes[2].y);
    double covered=0;
    for (size_t i=0;i<resized.boxes.size();++i) {
        covered+=resized.boxes[i].w*resized.boxes[i].h;
        for (size_t j=0;j<i;++j)
            assert(overlap(resized.boxes[i],resized.boxes[j],true)<=0 || overlap(resized.boxes[i],resized.boxes[j],false)<=0);
    }
    assert(covered==screen.w*screen.h);
    resized=resizeTiles({tl,br},request);
    assert(!resized.shared && same(resized.boxes[0],request) && same(resized.boxes[1],br.outer));
    // The bottom-left window leaves and rejoins a stack whose divider was moved.
    auto top=tl.outer; top.h+=100;
    const std::vector<OccupiedZone> occupied{{TopLeft,top}};
    assert(same(availableRegion(screen,BottomLeft,occupied),{-1920,536,600,300}));
    assert(same(availableRegion(screen,TopLeft,occupied),top));
    assert(same(availableRegion(screen,Right,occupied),right.outer));
}
