10 rem c64 llm / c64proginfo in commodore basic v2
20 rem w must be the first array: dma uses its float storage
25 i=0:su=0
30 dim w(255),x(255),y(255),r(95),q(95),a(95),sc(223,3),ma(3),de(3)
40 d=57088:eb=528384:pb=589824:ga=720896
41 dm=0:bh=0:bn=0:pg=0:nb=0:zz=0:er=0
42 ra=0:ln=0:rw=0:ok=0:i=0:aa=0:ab=0:si$=""
50 print chr$(14);chr$(8);chr$(147);chr$(159);"C64 LLM - BASIC Edition"
60 poke 53280,5:poke 53281,11:print chr$(5);"C64PROGINFO / BASIC V2":print
70 gosub 5000
80 if ok then 140
90 print chr$(158);"Load PROGINFO-BASIC.REU at address 0"
100 print chr$(5);"Enable a 4 MiB or larger REU."
110 print "Press RETURN to check again."
120 get ky$:if ky$<>chr$(13) then 120
130 goto 50
140 print chr$(5);"Model ready. Enter an English question."
150 print chr$(158);"? ";:pn$="":poke 53280,5
160 get ky$:if ky$="" then 160
170 if ky$=chr$(13) then 250
180 if ky$<>chr$(20) then 205
190 if len(pn$)=0 then 160
200 pn$=left$(pn$,len(pn$)-1):print ky$;:goto 160
205 if ky$=chr$(160) then ky$=chr$(32)
210 ii=asc(ky$):if ii>=193 and ii<=218 then ii=ii-128
220 if ii<32 or ii>94 or ii=92 or len(pn$)>=168 then 160
230 if ii>=65 and ii<=90 then ii=ii+32
240 pn$=pn$+chr$(ii):print ky$;:goto 160
250 if len(pn$)=0 then print:goto 150
260 print:print chr$(5);"Reading";:poke 53280,4:ts=ti
270 for ps=0 to len(pn$)-1:tk=asc(mid$(pn$,ps+1,1))-30:lg=0:gosub 1000
280 print ".";:next ps
290 tk=1:lg=1:gosub 1000:print:print chr$(5);
300 if tk=1 then 370
310 if tk=0 then print:goto 350
320 oy=tk+30:gosub 7000
350 if ps>=223 then 370
360 ps=ps+1:gosub 1000:goto 300
370 te=ti-ts:if te<0 then te=te+5184000
380 poke 53280,5:print:print chr$(159);"Elapsed";int(te*100/60+.5)/100;" sec"
390 print:goto 140

1000 rem run one character through the four transformer layers
1010 ra=eb+512*tk:ln=480:rw=145:gosub 6000
1020 for i=0 to 95:r(i)=w(i):next
1030 ra=pb+512*ps:gosub 6000
1040 for i=0 to 95:r(i)=r(i)+w(i):next
1050 for ly=0 to 3:lb=1048576+524288*ly:ca=3145728+262144*ly
1060 gn=2*ly:gosub 2000
1070 mb=lb:nc=96:nr=96:sr=512:gosub 3000
1080 for i=0 to 95:q(i)=y(i):next
1090 mb=lb+49152:gosub 3000
1100 for i=0 to 95:w(i)=y(i):next
1110 ra=ca+1024*ps:ln=480:rw=144:gosub 6000
1120 mb=lb+98304:gosub 3000
1130 for i=0 to 95:w(i)=y(i):next
1140 ra=ca+1024*ps+512:ln=480:rw=144:gosub 6000
1150 gosub 4000
1160 mb=lb+147456:nc=96:nr=96:sr=512:gosub 3000
1170 for i=0 to 95:r(i)=r(i)+y(i):next
1180 gn=2*ly+1:gosub 2000
1190 mb=lb+196608:nc=96:nr=256:sr=512:gosub 3000
1200 for i=0 to 255:x(i)=y(i):if x(i)<0 then x(i)=0
1210 next i
1220 mb=lb+327680:nc=256:nr=96:sr=2048:gosub 3000
1230 for i=0 to 95:r(i)=r(i)+y(i):next
1240 next ly
1250 if lg=0 then return
1260 gn=8:gosub 2000:mb=eb:nc=96:nr=97:sr=512:gosub 3000
1270 tk=0:mx=y(0):for i=1 to 96
1280 if y(i)>mx then mx=y(i):tk=i
1290 next i:return

2000 rem rms normalization with the selected gain vector
2010 su=0:for i=0 to 95:su=su+r(i)*r(i):next
2020 iv=1/sqr(su/96+.00001)
2030 ra=ga+512*gn:ln=480:rw=145:gosub 6000
2040 for i=0 to 95:x(i)=r(i)*iv*w(i):next:return

3000 rem matrix vector product. one dma per row into w()
3010 ln=nc*5:rw=145:nm=nc-1
3020 for jj=0 to nr-1:ra=mb+jj*sr:gosub 6000
3030 su=0:for i=0 to nm:su=su+x(i)*w(i):next
3040 y(jj)=su:next jj:return

4000 rem causal attention over the key/value floats in reu
4010 ln=480:rw=145
4020 if ps>0 then 4050
4030 ra=ca+512:gosub 6000:for i=0 to 95:x(i)=w(i):next
4040 return
4050 for h=0 to 3:ma(h)=-1e20:de(h)=0:next
4060 for i=0 to 95:a(i)=0:next
4070 for pp=0 to ps:ra=ca+1024*pp:gosub 6000
4080 for h=0 to 3:hs=h*24:he=hs+23:su=0
4090 for i=hs to he:su=su+q(i)*w(i):next
4100 vc=su*.2041241452:sc(pp,h)=vc:if vc>ma(h) then ma(h)=vc
4110 next h:next pp
4120 for pp=0 to ps:ra=ca+1024*pp+512:gosub 6000
4130 for h=0 to 3:hs=h*24:he=hs+23
4140 we=exp(sc(pp,h)-ma(h)):de(h)=de(h)+we
4150 for i=hs to he:a(i)=a(i)+we*w(i):next
4160 next h:next pp
4170 for h=0 to 3:hs=h*24:he=hs+23:iv=1/de(h)
4180 for i=hs to he:x(i)=a(i)*iv:next:next h
4190 return

5000 rem verify image marker and independent storage in both halves
5010 ok=0:ra=524288:ln=8:rw=145:gosub 6100
5020 if er then return
5030 si$="":for i=0 to 7:si$=si$+chr$(peek(dm+i)):next
5040 if si$<>chr$(80)+chr$(66)+chr$(65)+chr$(83)+"01"+chr$(13)+chr$(10) then return
5050 ra=2097136:ln=1:gosub 6100:if er then return
5060 aa=peek(dm):ra=4194288:gosub 6100:if er then return
5070 ab=peek(dm):ra=2097136:rw=144:poke dm,255-aa:gosub 6100
5080 if er then 5120
5090 rw=145:gosub 6100:if er or peek(dm)<>255-aa then 5120
5100 ra=4194288:gosub 6100:if er or peek(dm)<>ab then 5120
5110 ok=-1
5120 ra=2097136:rw=144:poke dm,aa:gosub 6100
5130 rw=145:gosub 6100:if er or peek(dm)<>aa then ok=0
5140 return

6000 rem model and cache dma. abort cleanly on a failed transfer
6010 gosub 6100:if not er then return
6020 poke 53280,2:print:print chr$(5);"REU transfer failed. Check image and RUN."
6030 end
6100 rem program standard 17xx dma into the first basic array payload
6110 dm=peek(47)+256*peek(48)+7
6120 bh=int(dm/256):bn=int(ra/65536):pg=int(ra/256)
6130 nb=int(ln/256):zz=peek(d)
6140 poke d+2,dm-256*bh:poke d+3,bh:poke d+4,ra-256*pg
6150 poke d+5,pg-256*bn:poke d+6,bn:poke d+7,ln-256*nb:poke d+8,nb
6160 poke d+9,0:poke d+10,0:poke d+1,rw
6170 er=(peek(d) and 64)=0:return

7000 rem ascii token to mixed-case petscii
7010 if oy>=97 and oy<=122 then print chr$(oy-32);:return
7020 if oy>=65 and oy<=90 then print chr$(oy+128);:return
7030 rem caret prints the native basic exponent sign
7040 if oy=92 or oy=95 or oy>=96 then oy=63
7050 print chr$(oy);:return
