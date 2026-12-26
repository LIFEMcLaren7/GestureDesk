from pathlib import Path
from hashlib import sha256
from urllib.request import urlopen
from zipfile import ZipFile
from io import BytesIO
import argparse

BASE = "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/"
ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
ASSETS = {
    "det.onnx": BASE + "rtmdet_nano_8xb32-300e_hand-267f9c8f.zip",
    "pose.onnx": BASE + "rtmpose-m_simcc-hand5_pt-aic-coco_210e-256x256-74fb594_20230320.zip",
    "body.onnx": BASE + "rtmpose-s_simcc-body7_pt-body7_420e-256x192-acd4a1ef_20230504.zip",
    "yunet.onnx": ZOO + "face_detection_yunet/face_detection_yunet_2023mar.onnx",
    "sface.onnx": ZOO + "face_recognition_sface/face_recognition_sface_2021dec.onnx",
    "hands.jpg": "https://storage.googleapis.com/mediapipe-tasks/hand_landmarker/woman_hands.jpg",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true", help="also fetch the test image")
    args = parser.parse_args()
    for name, url in ASSETS.items():
        if name == "hands.jpg" and not args.sample:
            continue
        path = Path(__file__).resolve().with_name(name)
        if path.exists() and sha256(path.read_bytes()).hexdigest() == HASHES[name]:
            print(name, "verified")
            continue
        print("Downloading", name, flush=True)
        with urlopen(url, timeout=120) as response:
            data = response.read()
        if url.endswith(".zip"):
            with ZipFile(BytesIO(data)) as archive:
                model, = [s for s in archive.namelist() if s.endswith(".onnx")]
                data = archive.read(model)
        if sha256(data).hexdigest() != HASHES[name]:
            raise ValueError("Unexpected asset checksum: " + name)
        temp = path.with_suffix(".tmp")
        temp.write_bytes(data)
        temp.replace(path)


HASHES = {
    "det.onnx": "568d3ea97a5b142488366b67e036b6a5cb0a1fef9087a710cb8e66b6979fbac2",
    "pose.onnx": "39e858936bca0f94c09847d4e70b68a51d6c0adac61f36b457fcadb54621cd29",
    "body.onnx": "9aeb635b83f86aea45cf45d85798f7eba1a162de8e0d721c44e54fe5eebaf47d",
    "yunet.onnx": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "sface.onnx": "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    "hands.jpg": "70cbeb38e198c9862202e0979c21a99b40ca980d3e7b250176c85b1636a40f12",
}

if __name__ == "__main__":
    main()
