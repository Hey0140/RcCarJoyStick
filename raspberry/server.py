# server.py (MQTT 기반 RC카 컨트롤러)

import json
import atexit
import car_control as car
import paho.mqtt.client as mqtt

# ===== MQTT 설정 =====
MQTT_BROKER = "127.0.0.1"  # 브로커 IP (같은 라즈베리에 모스키토면 localhost/127.0.0.1)
MQTT_PORT = 1883
MQTT_TOPIC_JOYSTICK = "rccar/joystick"
MQTT_TOPIC_CONTROL = "rccar/control"


# ===== MQTT 콜백 함수 =====

def on_connect(client, userdata, flags, reason_code, properties=None):
    print("[mqtt] Connected with result code:", reason_code)
    # 연결되면 토픽 구독
    client.subscribe(MQTT_TOPIC_JOYSTICK)
    client.subscribe(MQTT_TOPIC_CONTROL)
    print(f"[mqtt] Subscribed to: {MQTT_TOPIC_JOYSTICK}, {MQTT_TOPIC_CONTROL}")


def on_message(client, userdata, msg):
    print(f"[mqtt] Message on {msg.topic}: {msg.payload}")

    try:
        data = json.loads(msg.payload.decode("utf-8"))
    except json.JSONDecodeError:
        print("[mqtt] Invalid JSON payload")
        return

    # 조이스틱 입력 처리
    if msg.topic == MQTT_TOPIC_JOYSTICK:
        handle_joystick(data)

    # 버튼식 control 처리
    elif msg.topic == MQTT_TOPIC_CONTROL:
        handle_control(data)


# ===== 실제 제어 로직 =====

def handle_joystick(data: dict):
    """
    data 예: {"x": 1.0, "y": 18}
    x: -1 ~ 1
    y: 조향 오프셋 (CENTER_PWM 기준 + / -)
    """
    x = float(data.get("x", 0.0))
    y = float(data.get("y", 0.0))
    print(f"[server] joystick x={x}, y={y}")
    car.apply_joystick(x, y)


def handle_control(data: dict):
    """
    data 예: {"action": "forward"}
    """
    action = data.get("action")
    print("[server] control action =", action)

    if action == "forward":
        car.move_forward_straight()
    elif action == "back":
        car.drive_back()
    elif action == "left":
        car.move_forward_left()
    elif action == "right":
        car.move_forward_right()
    elif action == "center":
        car.steer_center()
    elif action == "stop":
        car.stop()
    else:
        print("[server] unknown action:", action)


# ===== 메인 =====

def main():
    # RC카 초기화
    car.init()
    atexit.register(car.cleanup)

    # MQTT 클라이언트 생성
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message

    print(f"[mqtt] Connecting to {MQTT_BROKER}:{MQTT_PORT} ...")
    client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)

    # 메시지 무한 루프
    print("[mqtt] Looping forever. Waiting for messages...")
    client.loop_forever()


if __name__ == "__main__":
    main()
