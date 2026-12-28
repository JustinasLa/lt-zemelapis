import numpy as np, cv2, json
from PIL import Image
a=np.array(Image.open('ref.png').convert('RGB')).astype(np.float32)
T=['Prūsai','Jotvingiai','Nadruviai','Skalviai','Žemaičiai','Lietuviai','Kuršiai','Žiemgaliai','Sėliai','Latgaliai']
C=np.array([[123,183,207],[219,216,148],[173,202,230],[190,219,225],[133,178,63],[156,196,135],[192,189,220],[210,217,52],[237,233,144],[195,184,40],
            [198,227,249],[248,235,228],[240,245,239]],np.float32)  # + jūra, kita sausuma, finai
d=np.linalg.norm(a[:,:,None,:]-C[None,None],axis=-1)
lab=d.argmin(-1); dmin=d.min(-1); lab[dmin>28]=-1
# žemėlapio rėmas: tik y 46..560, x 15..470
H,W=lab.shape; m=np.zeros_like(lab,bool); m[46:558,16:472]=True; lab[~m]=-1
np.save('lab.npy',lab)
pal=np.vstack([C,[[0,0,0]]]).astype(np.uint8)
Image.fromarray(pal[lab]).resize((W*2,H*2),Image.NEAREST).save('lab.png')
print(np.bincount(lab[lab>=0].ravel(),minlength=13))
