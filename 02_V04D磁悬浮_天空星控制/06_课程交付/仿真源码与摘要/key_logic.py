"""天空星 KEY 单键交互的离线模型，每毫秒输入一次 PA0 电平。脚本不访问硬件。"""
from pathlib import Path
import csv
def move(level,delta):
    return max(-1,min(1,level+delta))
class Key:
    def __init__(self):
        self.raw=self.held=self.ticks=self.age=self.release_count=0
        self.armed=self.started=self.fault=self.long=self.wait_release=False
        self.need_release=True
        self.level=self.window=0
        self.second=False
    def sample(self,val,ready=True,stable=True,fault=False):
        if fault or self.fault:
            self.fault=True
            self.armed=self.started=False
            self.level=self.window=0
            return 'fault'
        self.ticks=self.ticks+1 if val==self.raw else 1
        self.raw=val
        if self.need_release:
            if not val and self.ticks>=20:self.need_release=False
            return ''
        edge=self.held!=val and self.ticks>=20
        if edge:
            self.held=val
            if val:
                self.second=self.window>0
                self.window=0
                self.age=0
                self.long=False
                self.started=self.armed
            elif self.long:
                if self.wait_release and ready:
                    self.wait_release=False
                    self.armed=True
                    self.level=0
                    return 'enable'
                self.wait_release=False
            elif self.started and self.armed and stable:
                if self.second:
                    self.level=move(self.level,-1)
                    return 'down'
                self.window=250
                return ''
        if self.held:
            self.age+=1
            if self.age==1000:
                self.long=True
                self.window=self.level=0
                if self.armed:
                    self.armed=False
                    return 'stop'
                self.wait_release=ready
        if self.window:
            self.window-=1
            if self.window==0 and self.armed and stable:
                self.level=move(self.level,1)
                return 'up'
        return ''
def height_series(direction):
    """闭环已经建立，生成 0.5 s 和 2.5 s 处确认的反向事件对。"""
    key=Key()
    key.armed=True
    # 对长为 20 ms 的消抖器，松开后的第 20 个样本确认释放。
    def pulse(t,delta):
        if delta>0:return [(t-349,t-269)]
        return [(t-259,t-179),(t-99,t-19)]
    intervals=pulse(500,direction)+pulse(2500,-direction)
    rows=[]
    for ms in range(4000):
        val=int(any(lo<=ms<hi for lo,hi in intervals))
        e=key.sample(val)
        rows.append([ms,val,e,key.level,key.level*.30])
    assert [r[0] for r in rows if r[2]]==[500,2500]
    assert all(r[3]==(direction if 500<=r[0]<2500 else 0) for r in rows)
    return rows
if __name__=='__main__':
    k=Key()
    def batch(value,length,**kwargs):
        return [e for _ in range(length) if (e:=k.sample(value,**kwargs))]
    assert not batch(1,1700) and not k.armed
    batch(0,40)
    batch(1,1100,ready=False);batch(0,60,ready=False)
    assert not k.armed
    batch(1,1100);assert not k.armed
    assert batch(0,40)==['enable'] and k.armed
    assert not batch(1,9) and not batch(0,300)
    for level in (1,1):
        batch(1,70);assert batch(0,300)==['up'] and k.level==level
    for level in (0,-1,-1):
        batch(1,70);batch(0,70);batch(1,70)
        assert batch(0,300)==['down'] and k.level==level
    assert batch(1,1300)==['stop'] and not k.armed
    batch(0,70);assert not k.armed and not k.level
    batch(1,1200);batch(0,60);assert k.armed
    k.sample(0,fault=True);batch(1,1200);batch(0,60)
    assert not k.armed and k.fault
    for d in [1,-1]:
        rows=height_series(d)
        with open(Path(__file__).parent/('key_up.csv' if d>0 else 'key_down.csv'),'w',encoding='utf-8-sig',newline='') as f:
            c=csv.writer(f)
            c.writerow(['time_ms','PA0','event','level','target_mm'])
            c.writerows(rows)
    print('Key logic checks passed.')
