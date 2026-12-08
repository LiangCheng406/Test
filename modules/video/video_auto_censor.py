import os
import cv2
import glob
import shutil
import subprocess
import urllib.request
from tqdm import tqdm

# ==================== 模型自动准备 (仅 228KB) ====================

MODEL_NAME = "face_detection_yunet_2023mar.onnx"
# 优先使用国内镜像，失败自动切换官方源
MODEL_URLS = [
    "https://hf-mirror.com/opencv/face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx",
    "https://huggingface.co/opencv/face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx",
    "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
]

def ensure_yunet_model():
    """确保 YuNet 深度学习人脸检测模型存在（保存在纯英文脚本目录避免 OpenCV 中文路径报错）"""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    model_path = os.path.join(base_dir, MODEL_NAME)

    if os.path.exists(model_path) and os.path.getsize(model_path) > 100_000:
        return model_path

    print("正在自动下载轻量级 AI 人脸检测模型 YuNet (仅 228KB)...")
    for url in MODEL_URLS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp, open(model_path, "wb") as f:
                data = resp.read()
                if len(data) > 100_000:
                    f.write(data)
                    print(f"模型下载成功！已保存至: {model_path}")
                    return model_path
        except Exception:
            if os.path.exists(model_path):
                os.remove(model_path)
            continue

    raise RuntimeError(
        f"自动下载模型失败，请手动下载 {MODEL_NAME} 并放到以下目录：\n{base_dir}\n"
        f"下载地址：{MODEL_URLS[0]}"
    )


# ==================== 打码核心函数 ====================

def apply_mosaic(image, x1, y1, x2, y2):
    """自适应像素马赛克（脸越大，马赛克格越大，保证打码彻底）"""
    h_img, w_img = image.shape[:2]
    x1, y1 = max(0, int(x1)), max(0, int(y1))
    x2, y2 = min(w_img, int(x2)), min(h_img, int(y2))

    if x2 <= x1 or y2 <= y1:
        return image

    roi = image[y1:y2, x1:x2]
    h, w = roi.shape[:2]
    if h == 0 or w == 0:
        return image

    # 动态调整马赛克格子大小，防止特写人脸打码过细
    block_size = max(12, int(min(w, h) / 7))
    nw, nh = max(1, w // block_size), max(1, h // block_size)
    small = cv2.resize(roi, (nw, nh), interpolation=cv2.INTER_LINEAR)
    mosaic = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    image[y1:y2, x1:x2] = mosaic
    return image

def apply_blur(image, x1, y1, x2, y2):
    """自适应高斯模糊"""
    h_img, w_img = image.shape[:2]
    x1, y1 = max(0, int(x1)), max(0, int(y1))
    x2, y2 = min(w_img, int(x2)), min(h_img, int(y2))

    if x2 <= x1 or y2 <= y1:
        return image

    roi = image[y1:y2, x1:x2]
    ksize = max(31, int(min(x2 - x1, y2 - y1) / 3))
    ksize = ksize if ksize % 2 == 1 else ksize + 1
    image[y1:y2, x1:x2] = cv2.GaussianBlur(roi, (ksize, ksize), 0)
    return image


# ==================== AI 人脸处理主逻辑 ====================

class DeepFaceCensor:
    def __init__(self, method="mosaic", conf_threshold=0.72):
        """
        :param method: "mosaic"（马赛克） 或 "blur"（高斯模糊）
        :param conf_threshold: 人脸置信度阈值（0.70~0.85，越高越严格，几乎不可能误检文字）
        """
        if not hasattr(cv2, "FaceDetectorYN"):
            raise RuntimeError("当前 OpenCV 版本过低，请运行: pip install --upgrade opencv-python")

        self.method = method
        self.script_dir = os.path.dirname(os.path.abspath(__file__))
        model_path = ensure_yunet_model()

        # 初始化 YuNet 深度学习人脸检测器
        self.detector = cv2.FaceDetectorYN.create(
            model_path,
            "",
            (320, 320),
            conf_threshold,
            0.3,
            5000
        )

    def censor_area(self, frame, x1, y1, x2, y2):
        if self.method == "mosaic":
            return apply_mosaic(frame, x1, y1, x2, y2)
        else:
            return apply_blur(frame, x1, y1, x2, y2)

    def process_frame(self, frame):
        h, w = frame.shape[:2]

        # 缩放推理：控制长边不超过 960px，兼顾远景小脸、特写大脸以及极速推理
        max_side = 960
        scale = 1.0
        if max(h, w) > max_side:
            scale = max_side / float(max(h, w))
            det_w, det_h = int(w * scale), int(h * scale)
            det_img = cv2.resize(frame, (det_w, det_h), interpolation=cv2.INTER_LINEAR)
        else:
            det_w, det_h = w, h
            det_img = frame

        self.detector.setInputSize((det_w, det_h))
        _, faces = self.detector.detect(det_img)

        if faces is not None:
            for face in faces:
                fx, fy, fw, fh = face[:4]
                # 映射回原视频真实分辨率
                fx, fy, fw, fh = fx / scale, fy / scale, fw / scale, fh / scale

                # 适度外扩 12%，确保全脸（额头与下巴）完全覆盖
                pad_w, pad_h = fw * 0.12, fh * 0.12
                x1 = max(0, int(fx - pad_w))
                y1 = max(0, int(fy - pad_h))
                x2 = min(w, int(fx + fw + pad_w))
                y2 = min(h, int(fy + fh + pad_h))

                frame = self.censor_area(frame, x1, y1, x2, y2)

        return frame

    def process_video(self, input_video_path, output_video_path):
        # 防止 Windows 下 OpenCV 读取中文路径失败的兜底机制
        temp_in = None
        read_path = input_video_path
        cap = cv2.VideoCapture(read_path)

        if not cap.isOpened():
            ext = os.path.splitext(input_video_path)[1]
            temp_in = os.path.join(self.script_dir, f"_temp_in_{os.getpid()}{ext}")
            shutil.copy2(input_video_path, temp_in)
            read_path = temp_in
            cap = cv2.VideoCapture(read_path)

        if not cap.isOpened():
            print(f"无法打开视频: {input_video_path}")
            if temp_in and os.path.exists(temp_in):
                os.remove(temp_in)
            return

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        # 写入临时英文路径，防止 VideoWriter 遇到中文路径静默失败
        temp_out = os.path.join(self.script_dir, f"_temp_out_{os.getpid()}.mp4")
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(temp_out, fourcc, fps, (width, height))

        try:
            pbar = tqdm(total=total_frames, desc=f"AI 处理人脸: {os.path.basename(input_video_path)}")
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                processed_frame = self.process_frame(frame)
                out.write(processed_frame)
                pbar.update(1)
            pbar.close()
        finally:
            cap.release()
            out.release()

        # 合并音轨并输出到最终中文目录
        self._merge_audio(input_video_path, temp_out, output_video_path)

        if temp_in and os.path.exists(temp_in):
            os.remove(temp_in)

    def _merge_audio(self, original_video, processed_temp, final_output):
        try:
            cmd = [
                'ffmpeg', '-y',
                '-i', processed_temp,
                '-i', original_video,
                '-c:v', 'copy',
                '-c:a', 'aac',
                '-map', '0:v:0',
                '-map', '1:a:0?',
                '-shortest', final_output
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            if os.path.exists(processed_temp):
                os.remove(processed_temp)
        except Exception:
            # 无 ffmpeg 时直接将无声视频移动至目标位置
            if os.path.exists(final_output):
                os.remove(final_output)
            shutil.move(processed_temp, final_output)


# ==================== 批量文件夹处理 ====================

def batch_process(input_dir, output_dir, method="mosaic", conf_threshold=0.72):
    if not os.path.exists(input_dir):
        print(f"输入文件夹不存在: {input_dir}")
        return
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    extensions = ("*.mp4", "*.avi", "*.mov", "*.mkv")
    video_files = []
    for ext in extensions:
        video_files.extend(glob.glob(os.path.join(input_dir, ext)))

    if not video_files:
        print(f"在目录【{input_dir}】下未找到任何支持的视频文件！")
        return

    print(f"共发现 {len(video_files)} 个视频待处理。")
    censor = DeepFaceCensor(method=method, conf_threshold=conf_threshold)

    for vid_path in video_files:
        base_name = os.path.basename(vid_path)
        out_name = os.path.splitext(base_name)[0] + "_censored.mp4"
        out_path = os.path.join(output_dir, out_name)

        print(f"\n开始处理: {base_name} -> {out_name}")
        censor.process_video(vid_path, out_path)

    print("\n全部处理完成！已存入输出文件夹。")


if __name__ == "__main__":
    INPUT_FOLDER = r"D:\桌面\01视频素材\日常工作\ai视觉工程师\input"
    OUTPUT_FOLDER = r"D:\桌面\01视频素材\日常工作\ai视觉工程师\output"

    # 打码方式: "mosaic"（马赛克） 或 "blur"（高斯模糊）
    CENSOR_TYPE = "blur"

    # 人脸严格度 (推荐 0.72):
    # - 如果极个别远景小脸没打上，可微调降至 0.60
    # - 如果想极其严格防止任何背景误检，可调高至 0.80
    CONF_THRESHOLD = 0.72

    batch_process(
        input_dir=INPUT_FOLDER,
        output_dir=OUTPUT_FOLDER,
        method=CENSOR_TYPE,
        conf_threshold=CONF_THRESHOLD
    )