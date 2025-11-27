import cv2
import requests
import sys
import os

API_KEY = "6McDnAJVm0xx9oFmOe-9IXe0EVB-XptO"
API_SECRET = "3Y7jiiuHxFrSXFT4WXGBt4lTdyvvHkFx"

COMPARE_URL = "https://api-us.faceplusplus.com/facepp/v3/compare"


def capture_webcam_image(output_path="live.jpg"): #Aqui se guarda la imagen capturada
    cam = cv2.VideoCapture(0)

    if not cam.isOpened():
        print("❌ Error: Cannot open camera.")
        return None

    print("Camera ready. Press SPACE to capture your face.")
    while True:
        ret, frame = cam.read()
        cv2.imshow("Press SPACE to capture", frame)

        key = cv2.waitKey(1)
        if key == 32:  # SPACE
            cv2.imwrite(output_path, frame)
            print(f"✔ Captured live image → {output_path}")
            break
        elif key == 27:  # ESC
            print("❌ Cancelled.")
            cam.release()
            cv2.destroyAllWindows()
            return None

    cam.release()
    cv2.destroyAllWindows()
    return output_path



def compare_faces(img1_path, img2_path):
    files = {
        "image_file1": open(img1_path, "rb"),
        "image_file2": open(img2_path, "rb")
    }

    data = {
        "api_key": API_KEY,
        "api_secret": API_SECRET
    }

    response = requests.post(COMPARE_URL, data=data, files=files)
    return response.json()



def main():
    if len(sys.argv) < 2:
        print("Usage: python faceid_compare.py reference.jpg")
        return

    reference_image = sys.argv[1]

    if not os.path.exists(reference_image):
        print(f"❌ Error: File '{reference_image}' not found.")
        return

    print("\n📸 STEP 1: Open camera and capture face")
    live_image = capture_webcam_image()

    if live_image is None:
        return

    print("\n🔍 STEP 2: Comparing faces…")
    result = compare_faces(reference_image, live_image)

    if "confidence" not in result:
        print("\n❌ API Error:")
        print(result)
        return

    confidence = result["confidence"]

    print("\n================================")
    print(" FACE MATCH RESULT")
    print("================================")
    print("Confidence score:", confidence)

    if confidence >= 75:
        print("✅ MATCH — Same person!")
    else:
        print("❌ NOT A MATCH — Different person")

    print("================================\n")


if __name__ == "__main__":
    main()

#      python faceid_compare.py "INE2.jpeg"    <----- Aqui se pone la imagen de referencia y se corre en la terminal

