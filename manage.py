"""Stop only this checkout's tracked server and its analyzer children."""
import sys
from pathlib import Path
import psutil


def stop():
    root=Path(__file__).resolve().parent
    pid_file=root/'servidor.pid'
    if not pid_file.exists():print('Nenhum servidor registrado.');return
    try:
        process=psutil.Process(int(pid_file.read_text().strip()))
        expected=str(root/'server.py').casefold()
        if not any(arg.strip('"').casefold()==expected for arg in process.cmdline()):
            raise RuntimeError('O PID não corresponde a este servidor; nenhum processo foi encerrado.')
        children=process.children(recursive=True)
        for child in reversed(children):
            try:child.terminate()
            except psutil.NoSuchProcess:pass
        process.terminate()
        _,alive=psutil.wait_procs(children+[process],timeout=5)
        for child in alive:
            try:child.kill()
            except psutil.NoSuchProcess:pass
        print('Servidor deste projeto encerrado.')
    except psutil.NoSuchProcess:print('O servidor registrado já foi encerrado.')


if __name__=='__main__':
    if sys.argv[1:]!=['stop']:raise SystemExit('Uso: python manage.py stop')
    stop()
