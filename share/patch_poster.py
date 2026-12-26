# -*- coding: utf-8 -*-
import io

p = r'C:/Users/Administrator/WorkBuddy/2026-12-07-02-55-31/share/poster.html'
s = io.open(p, encoding='utf-8').read()

rep = [
    ('.pad{position:relative;z-index:1;width:100%;padding:56px 50px 44px;', '.pad{position:relative;z-index:1;width:100%;padding:46px 50px 34px;'),
    ('.kicker{font-size:24px;letter-spacing:.42em;color:#d39a33;text-indent:.42em;margin-bottom:18px}', '.kicker{font-size:21px;letter-spacing:.44em;color:#d39a33;text-indent:.44em;margin-bottom:12px}'),
    ('font-size:74px;line-height:1.12;', 'font-size:60px;line-height:1.14;'),
    ('.sub{margin-top:20px;font-size:27px;letter-spacing:.08em;', '.sub{margin-top:14px;font-size:24px;letter-spacing:.04em;white-space:nowrap;'),
    ('.frame{margin-top:32px;width:980px;', '.frame{margin-top:26px;width:980px;'),
    ('.foot{margin-top:34px;', '.foot{margin-top:28px;'),
    ('.qrbox{width:196px;height:196px;', '.qrbox{width:176px;height:176px;'),
    ('.ftxt .l1{font-size:32px;', '.ftxt .l1{font-size:30px;'),
    ('.ftxt .l2{font-size:22px;', '.ftxt .l2{font-size:19px;'),
    ('.ftxt .l3{font-size:21px;', '.ftxt .l3{font-size:20px;'),
    ('.rule{margin-top:26px;', '.rule{margin-top:24px;'),
    ('.sign{margin-top:18px;', '.sign{margin-top:16px;'),
    ('font-size:32px;text-align:center;white-space:nowrap}', 'font-size:30px;text-align:center;white-space:nowrap}'),
    ('<b>We Wish You a Merry Christmas</b> · 虚拟 Launchpad 现场栅格演奏台 · 135 BPM', '<b>We Wish You a Merry Christmas</b> · 虚拟 Launchpad 演奏台 · 135 BPM'),
]
for a, b in rep:
    if a not in s:
        print('MISS', a[:70])
        continue
    s = s.replace(a, b, 1)
io.open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('patched')
