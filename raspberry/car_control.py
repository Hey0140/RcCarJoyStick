# car_control.py
# RC카 하드웨어 제어 전용 모듈 (조이스틱 x,y 입력 대응)

from Raspi_MotorHAT import Raspi_MotorHAT, Raspi_DCMotor
from Raspi_PWM_Servo_Driver import PWM

# ====== 서보 PWM 기준값/범위 ======
CENTER_PWM = 345   # 가운데
LEFT_PWM   = 420   # 최대로 왼쪽 (기존 LEFT)
RIGHT_PWM  = 250   # 최대로 오른쪽 (기존 RIGHT)

MIN_PWM = RIGHT_PWM  # 250
MAX_PWM = LEFT_PWM   # 420

# 전역 객체 (init()에서 초기화)
mh = None
myMotor: Raspi_DCMotor | None = None
servo: PWM | None = None


def init():
    """
    라즈베리파이에서 서버 켤 때 한 번만 호출.
    모터 HAT / 서보 PWM 초기화.
    """
    global mh, myMotor, servo
    print("[car] init() called")

    # 모터 HAT 초기화 (주소 0x6f은 원래 코드 그대로)
    mh = Raspi_MotorHAT(addr=0x6f)
    myMotor = mh.getMotor(2)  # 2번 채널 사용

    # 서보 PWM 초기화
    servo = PWM(0x6F)
    servo.setPWMFreq(60)  # 60Hz

    # 기본 상태: 정지 + 앞바퀴 중앙
    steer_center()
    stop()
    print("[car] init done")


def cleanup():
    """
    프로그램 종료 시 호출 (서버 종료 등).
    모터 정지.
    """
    print("[car] cleanup() called")
    try:
        stop()
    except Exception as e:
        print("[car] cleanup error:", e)


# ====== 내부 헬퍼 함수 ======

def _set_servo_pwm(pwm_val: int):
    """서보 PWM 값을 안전 범위(MIN~MAX)에 맞춰 설정"""
    if servo is None:
        print("[car] servo not initialized")
        return

    # 범위 클램프
    pwm_val = max(MIN_PWM, min(MAX_PWM, int(pwm_val)))
    print(f"[car] set servo pwm = {pwm_val}")
    servo.setPWM(0, 0, pwm_val)


# ───────── 서보(앞바퀴) 조향 ─────────

def steer_center():
    """앞바퀴 정면 (CENTER_PWM)"""
    print("[car] steer_center")
    _set_servo_pwm(CENTER_PWM)


def steer_left():
    """앞바퀴 왼쪽 끝(LEFT_PWM)"""
    print("[car] steer_left")
    _set_servo_pwm(LEFT_PWM)


def steer_right():
    """앞바퀴 오른쪽 끝(RIGHT_PWM)"""
    print("[car] steer_right")
    _set_servo_pwm(RIGHT_PWM)


def steer_with_offset(offset: float):
    """
    조향 오프셋(예: +18, -18)을 받아서
    CENTER_PWM + offset 형태로 조향.
    """
    target = CENTER_PWM + offset
    print(f"[car] steer_with_offset offset={offset} → target={target}")
    _set_servo_pwm(target)


# ───────── 뒷바퀴(구동 모터) ─────────

def drive_forward(speed: int = 100):
    """앞으로 전진 (기본 speed=100)"""
    print(f"[car] drive_forward speed={speed}")
    if myMotor is None:
        print("[car] motor not initialized")
        return
    myMotor.setSpeed(speed)
    myMotor.run(Raspi_MotorHAT.FORWARD)


def drive_back(speed: int = 100):
    """뒤로 후진 (기본 speed=100)"""
    print(f"[car] drive_back speed={speed}")
    if myMotor is None:
        print("[car] motor not initialized")
        return
    myMotor.setSpeed(speed)
    myMotor.run(Raspi_MotorHAT.BACKWARD)


def stop():
    """정지 + 앞바퀴 중앙"""
    print("[car] stop()")
    if myMotor is not None:
        myMotor.run(Raspi_MotorHAT.RELEASE)
    if servo is not None:
        _set_servo_pwm(CENTER_PWM)


# ───────── 기존 복합 동작 (그대로 유지) ─────────

def move_forward_straight(speed: int = 100):
    """앞바퀴 정면 + 전진"""
    print("[car] move_forward_straight")
    steer_center()
    drive_forward(speed)


def move_forward_left(speed: int = 100):
    """앞바퀴 왼쪽 + 전진"""
    print("[car] move_forward_left")
    steer_left()
    drive_forward(speed)


def move_forward_right(speed: int = 100):
    """앞바퀴 오른쪽 + 전진"""
    print("[car] move_forward_right")
    steer_right()
    drive_forward(speed)


# ───────── ✅ 조이스틱(x,y) 입력용 함수 ─────────

def apply_joystick(x: float, y: float):
    """
    조이스틱 입력을 받아 RC카 제어.
    - x: -1.0 ~ 1.0 (전/후진)
      * x > 0 → 전진 (크기에 따라 속도)
      * x < 0 → 후진 (크기에 따라 속도, 이때는 방향 없이 직진)
      * x ≈ 0 → 정지
    - y: 조향 오프셋 (예: +18, -18)
      * 전진할 때만 조향 값을 사용 (x > 0)
      * 후진일 때(x < 0)는 방향 없이 직진하도록 중앙 조향

    사용 예:
      apply_joystick( 1.0,  18)  → 앞으로 + 약간 오른쪽/왼쪽 (offset에 따라)
      apply_joystick(-1.0,  18)  → 뒤로 직진 (y는 무시, 앞바퀴 중앙)
      apply_joystick( 0.0,  18)  → 정지 + 바퀴만 꺾기
    """
    print(f"[car] apply_joystick x={x}, y={y}")

    # 1) 조향 처리
    # x > 0 (전진)일 때만 조향 오프셋 적용
    # x < 0 (후진)은 방향 없이 직진: 중앙으로 맞춤
    # x ≈ 0 (정지)는 바퀴만 돌리고 싶을 수도 있어서 y 적용
    THRESH = 0.1

    if x > THRESH:
        # 전진: 조향 오프셋 사용
        steer_with_offset(-y)
    elif x < -THRESH:
        # 후진: 방향 없이 직진
        steer_with_offset(-y)
    else:
        # 거의 멈춤: 속도는 0, 조향은 y만큼 돌려보기
        steer_with_offset(y)

    # 2) 구동 모터 처리
    if x > THRESH:
        # 전진: x 크기에 비례해서 속도 조절 (0~1 → 0~100)
        speed = int(min(abs(x), 1.0) * 100)
        if speed < 30:
            speed = 30  # 너무 느리면 안 움직일 수 있으니 최소 속도
        drive_forward(speed)
    elif x < -THRESH:
        # 후진: 마찬가지로 속도 비례
        speed = int(min(abs(x), 1.0) * 100)
        if speed < 30:
            speed = 30
        drive_back(speed)
    else:
        # 정지
        stop()
