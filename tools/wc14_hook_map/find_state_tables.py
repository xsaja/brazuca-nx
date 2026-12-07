import struct
img=open('out/renut_image.bin','rb').read(); B=0x82000000
def code(v): return 0x82000000<=v<0x83000000 and not v&3
n=len(img)//4; W=struct.unpack('>%dI'%n,img[:n*4])
for i in range(n-60):
    c=0;j=i
    while j+2<n and code(W[j]) and code(W[j+1]) and not code(W[j+2]) and W[j]!=W[j+1]: j+=3;c+=1
    if c>=15 and (i<3 or not(code(W[i-3]) and code(W[i-2]) and not code(W[i-1]))):
        print(hex(B+i*4),c,' '.join('%08X'%W[i+k] for k in range(12)))
