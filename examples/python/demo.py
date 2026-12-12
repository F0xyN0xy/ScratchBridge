# pyright: reportUndefinedVariable=false
def when_green_flag_clicked():
    move(10)
    turn(15)
    say("Hello from ScratchBridge!")
    for _ in range(3):
        move(5)
