import os,sys;sys.path.insert(0,'app');import net
open(os.environ['OUT']+'/multi.mp4','wb').write(net.fetch('https://platform-outputs.agnes-ai.space/videos/agnes-video-2.5/task_4F1mySdWhQPjp93OEWfxox9fSUpixU5F.mp4')[0]);print('ok')
