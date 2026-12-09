"""Render the original EMBERFALL listening prototypes (NumPy + SoundFile).

Score syntax per bar: offset:length:velocity:pitch[+pitch...], in quarter beats.
Each part and chord voicing is written out. No runtime mixer dependency here.
"""
import argparse
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

RATE = 44100

# Bar 1–4: statement; 5–8: response and cadence.
EXPLORE = {
    'keys': (
        '.5:1.3:.67:D4 2:0.48:.57:F4 2.65:.74:.54:E4 3.5:1.25:.60:A4',
        '1:.85:.42:F4 2.5:1.1:.46:A4',
        '.5:1.05:.62:D5 2:.55:.55:F5 2.75:.62:.48:E5 3.5:1.45:.56:A4',
        '1:1.5:.52:G4 3:.72:.40:E4',
        '0:1.32:.58:G4 1.75:.52:.49:Bb4 2.5:.80:.47:A4 3.5:1.25:.54:D5',
        '1:.95:.48:C5 2.5:1.22:.42:Bb4',
        '0:1.2:.53:D5 1.75:.62:.47:C#5 2.75:.8:.48:E4 3.6:.6:.41:C#4',
        '.5:1.7:.61:D4 1.25:.88:.36:A4',
    ),
    'bow': (
        '1.4:2.3:.36:F3+A3','0:2.5:.43:F3+A3','0:3.55:.38:F3+C4','0:3.0:.43:G3+D4',
        '0:3.0:.46:G3+Bb3','0:3.0:.36:F3+Bb3','0:1.55:.33:G3+D4 1.75:2:.45:G3+C#4','0:2.35:.37:F3+A3',
    ),
    'root': (
        '0:1.76:.56:D2','0:1.6:.48:Bb2','0:1.92:.50:A2','0:1.72:.46:C3',
        '0:2.1:.58:G2','0:1.85:.50:Bb2','0:2.1:.49:A2','0:1.9:.56:D2',
    ),
}

FOUNDRY = {
    'plate': (
        '.5:.51:.66:D4 1.25:.42:.56:F4 2:.62:.51:Eb4 3:.9:.58:A3',
        '1:.6:.45:Bb3 3.25:1.08:.53:Eb4',
        '.5:.55:.66:D4 1.25:.44:.58:F4 2:.63:.56:G4 3.5:.92:.57:D4',
        '0:1.1:.59:A3 3:.79:.54:D4',
        '1:.66:.59:F4 2:.53:.54:G4 3.25:1.25:.59:Bb4',
        '0:.61:.63:G4 1.25:.46:.54:F4 2:.64:.49:D4 3.5:.96:.52:Bb3',
        '1:.85:.53:Eb4 3:1.13:.52:G4',
        '.5:.7:.54:E4 1.5:.52:.48:C#4 3:.54:.56:A3',
    ),
    'reed': (
        '0:4.32:.39:F3+A3','0:4.42:.48:Eb3+Bb3','0:4.31:.48:G3+Bb3','0:3.4:.38:F3+A3',
        '0:4.32:.49:F3+Bb3','0:3.95:.43:G3+Bb3','0:3.8:.41:Eb3+G3','0:3.2:.46:G3+C#4',
    ),
    'root': (
        '0:2.35:.62:D2 3:1.28:.46:D2','0:3.72:.55:D2','0:2.27:.60:D2 3:1.18:.47:D2','0:3.88:.55:D2',
        '0:2.19:.59:Bb2','0:2.52:.55:G2','0:3.6:.54:D2','0:2.85:.60:A2',
    ),
    'anvil': (
        '0:.46:.61:D2 3:.39:.43:D2','3.5:.49:.54:Eb2','0:.42:.62:D2 3:.37:.53:D2','2.75:.43:.46:A2',
        '0:.44:.55:Bb2','0:.41:.58:G2 3:.45:.53:G2','3:.41:.49:D2','0:.43:.67:A2',
    ),
}

WARDEN = {
    'horn': (
        '.5:.89:.68:D3 1.5:.47:.62:F3 2.25:.48:.58:E3 3:1.6:.71:A3',
        '1:.83:.59:G3 2.3:1.3:.61:D4',
        '0:1.17:.68:F3 1.5:.64:.60:Bb3 2.5:1.13:.60:A3',
        '0:1.18:.64:D4 1.5:.63:.68:C#4 2.75:.90:.73:E4',
        '.25:.88:.78:D4 1.25:.49:.71:F4 2:.54:.66:E4 2.75:1.8:.80:A4',
        '1:1.12:.71:G4 2.5:1.20:.71:Eb4',
        '0:1.1:.76:Eb4 1.5:.61:.72:E4 2.5:1.29:.82:C#4',
        '0:2.18:.76:D4',
    ),
    'bow': (
        '0:3.9:.44:A3+F4','0:3.8:.49:Bb3+G4','0:3.9:.48:Bb3+F4',
        '0:1.3:.48:G3+D4 1.55:2.18:.53:G3+C#4',
        '0:3.85:.55:A3+F4','0:3.72:.60:Bb3+G4','0:3.57:.57:G3+Bb3','0:2.88:.49:D4+A4',
    ),
    'root': (
        '0:2.31:.69:D2','0:2.63:.64:G2','0:1.35:.62:Bb2 2.25:1.45:.61:F2','0:3.48:.63:A2',
        '0:2.02:.75:D2 2.5:.9:.64:A2','0:3.42:.74:D2','0:3.55:.78:A2','0:2.35:.77:D2',
    ),
    'anvil': (
        '0:.55:.62:D2','2.5:.49:.47:G2','0:.5:.61:Bb2','2.75:.50:.59:A2',
        '0:.66:.73:D2 2.5:.38:.58:A2','1.5:.55:.70:D2','0:.49:.69:A2 2.5:.44:.75:A2','0:.70:.82:D2',
    ),
}

CUES = {
    'ashen-road': (72, 4, -24, EXPLORE),
    'cooling-works': (90, 5, -23, FOUNDRY),
    'open-the-core': (112, 4, -20, WARDEN),
}

# gain, pan, attack, release in seconds. These are original patches.
PATCHES = {
    'keys': (.27, -.30, .012, .36),
    'bow': (.095, .34, .24, .32),
    'root': (.18, -.04, .035, .22),
    'plate': (.24, -.28, .008, .39),
    'reed': (.079, .28, .18, .27),
    'horn': (.23, -.16, .10, .22),
    'anvil': (.19, .20, .006, .27),
}
PITCH_CLASS = {'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}


def frequency(note):
    m = re.fullmatch(r'([A-G])([#b]?)(-?\d+)',note)
    if not m:
        raise ValueError(f'invalid pitch: {note}')
    letter, accidental, octave = m.groups()
    semitone=12*(int(octave)+1)+PITCH_CLASS[letter]+{'#':1,'b':-1,'':0}[accidental]
    return 440*2**((semitone-69)/12)


def synth(part, pitch, length):
    _, _, attack, release = PATCHES[part]
    n = round((length+release)*RATE)
    t = np.arange(n)/RATE
    gate = np.sin(np.minimum(1,t/attack)*math.pi/2)**2
    gate *= np.cos(np.clip((t-length)/release,0,1)*math.pi/2)**2
    a = math.tau*frequency(pitch)*t
    a = a + .045*np.sin(math.tau*4.1*t)*(1-np.exp(-3*t))
    if part=='keys':
        tone=(.68*np.sin(a)*np.exp(-1.32*t)+.24*np.sin(a*2.003)*np.exp(-3*t)
              +.12*np.sin(a*3.001)*np.exp(-6*t)+.06*np.sin(a*4.05)*np.exp(-13*t))
    elif part=='bow':
        tone=(.67*np.sin(a)+.25*np.sin(a*2+.2)+.09*np.sin(a*3)+.04*np.sin(a*4.005))
        tone*=.88+.12*np.sin(math.tau*1.13*t)
    elif part=='root':
        tone=(.79*np.sin(a)+.17*np.sin(a*2)+.055*np.sin(a*3))*np.exp(-t*.55)
    elif part=='plate':
        tone=(.67*np.sin(a)*np.exp(-1.7*t)+.19*np.sin(a*2.01)*np.exp(-3*t)
              +.13*np.sin(a*2.76)*np.exp(-5.7*t)+.07*np.sin(a*4.18)*np.exp(-14*t))
    elif part=='reed':
        tone=(.70*np.sin(a)+.19*np.sin(a*2)+.18*np.sin(a*3.01)+.045*np.sin(a*5))
        tone*=.93+.07*np.sin(math.tau*2.07*t)
    elif part=='horn':
        sw=.30+.70*(1-np.exp(-5.5*t))
        tone=.69*np.sin(a)+sw*(.23*np.sin(a*2-.1)+.13*np.sin(a*3)+.06*np.sin(a*4))
    else:
        thump=a+7.2*(1-np.exp(-t*42))
        tone=(.66*np.sin(thump)*np.exp(-11*t)+.21*np.sin(a*3.32)*np.exp(-18*t)
              +.13*np.sin(a*8.72)*np.exp(-26*t))
    return tone*gate


def render(bpm, meter, rms_target, score):
    beat=60/bpm
    n=round(meter*8*beat*RATE)
    mix=np.zeros((n,2),dtype=np.float64)
    for part,bars in score.items():
        assert len(bars)==8
        gain,pan,_,_=PATCHES[part]
        left,right=np.sqrt((1-pan)/2),np.sqrt((1+pan)/2)
        for bar,events in enumerate(bars):
            for event in events.split():
                offset,length,velocity,pitches=event.split(':')
                offset,length,velocity=map(float,(offset,length,velocity))
                assert 0<=offset<meter and length>0 and 0<velocity<=1, event
                start=round((bar*meter+offset)*beat*RATE)
                for pitch in pitches.split('+'):
                    mono=synth(part,pitch,length*beat)*gain*velocity
                    end=min(n,start+len(mono))
                    mix[start:end,0]+=mono[:end-start]*left
                    mix[start:end,1]+=mono[:end-start]*right
    # Quiet early room reflections with an opposing stereo return.
    dry=mix.copy()
    for delay,amt in ((.047,.13),(.081,.09),(.137,.055),(.199,.029)):
        d=round(delay*RATE)
        mix[d:]+=dry[:-d,::-1]*amt
    mix-=mix.mean(axis=0)
    taper=round(.045*RATE)
    ramp=np.sin(np.linspace(0,math.pi/2,taper))**2
    mix[:taper]*=ramp[:,None]
    mix[-taper:]*=ramp[::-1,None]
    peak=np.max(np.abs(mix))
    rms=np.sqrt(np.mean(mix**2))
    return mix*min(10**(-3/20)/peak,10**(rms_target/20)/rms)


def db(amplitude):
    return round(20*math.log10(max(1e-12,float(amplitude))),2)


def verify(path, expected_frames):
    rate=sf.info(path).samplerate
    samples=np.concatenate(list(sf.blocks(path,blocksize=4096,dtype="float32",always_2d=True)))
    assert samples.shape==(expected_frames,2) and rate==RATE
    assert np.isfinite(samples).all()
    peak=np.max(np.abs(samples))
    seam=np.max(np.abs(samples[0]-samples[-1]))
    assert .07<peak<.92 and seam<.002, (path,peak,seam)
    return dict(duration_s=round(len(samples)/RATE,4),sample_rate=rate,channels=2,
                sample_peak_dbfs=db(peak),rms_dbfs=db(np.sqrt(np.mean(samples**2))),
                dc_dbfs=db(np.max(np.abs(samples.mean(axis=0)))),
                seam_step_dbfs=db(seam),clipped_samples=int(np.count_nonzero(np.abs(samples)>=1)))


def check_playback(output):
    import pygame as pg

    pg.mixer.init(RATE,-16,2,512)
    try:
        for cue in CUES:
            path=output/f'{cue}.ogg'
            end=sf.info(path).duration
            start=end-.40
            pg.mixer.music.load(str(path))
            pg.mixer.music.set_volume(.15)
            pg.mixer.music.play(0,start)
            pg.time.wait(700)
            assert not pg.mixer.music.get_busy(), (cue,'non-looping playback did not end')
            pg.mixer.music.play(-1,start)
            pg.time.wait(700)
            assert pg.mixer.music.get_busy() and pg.mixer.music.get_pos()>=400, (cue,'loop exited')
            pg.mixer.music.stop()
            pg.mixer.music.unload()
    finally:
        pg.mixer.music.stop()
        pg.mixer.quit()
        pg.quit()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=Path(__file__).resolve().parent/'music-review')
    p.add_argument('--playback',action='store_true',help='check end and loop behavior through the SDL mixer')
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    report={}
    for name,score in CUES.items():
        wave=render(*score)
        path=args.output/f'{name}.ogg'
        with TemporaryDirectory(dir=args.output) as tmp:
            candidate=Path(tmp)/path.name
            with sf.SoundFile(candidate,'w',RATE,2,format='OGG',subtype='VORBIS') as encoder:
                for i in range(0,len(wave),4096):
                    encoder.write(wave[i:i+4096].astype('float32'))
            report[name]=verify(candidate,len(wave))
            candidate.replace(path)
    if args.playback:
        check_playback(args.output)
        report['playback']='SDL_mixer: non-looping playback ended and looping remained active for each cue'
    result=json.dumps(report,indent=2)+'\n'
    (args.output/'validation.json').write_text(result,encoding='utf-8')
    print(result,end='')


if __name__=='__main__':
    main()
