import os
from PIL import Image

def crop_center_images(input_dir: str, output_dir: str, target_w: int, target_h: int):
    os.makedirs(output_dir, exist_ok=True)
    support_ext = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

    for fname in os.listdir(input_dir):
        if not fname.lower().endswith(support_ext):
            continue
        in_path = os.path.join(input_dir, fname)
        out_path = os.path.join(output_dir, fname)

        try:
            with Image.open(in_path) as img:
                w, h = img.size
                # 计算居中裁剪坐标
                left = (w - target_w) / 2
                top = (h - target_h) / 2
                right = left + target_w
                bottom = top + target_h

                # 原图不够大，跳过
                if left < 0 or top < 0:
                    print(f"[跳过] {fname} 原图 {w}×{h} 小于目标 {target_w}×{target_h}")
                    continue

                crop_img = img.crop((left, top, right, bottom))
                crop_img.save(out_path)
                print(f"[成功] {fname}")
        except Exception as err:
            print(f"[失败] {fname} | {err}")


if __name__ == "__main__":
    # -------------------------- 这里改参数 --------------------------
    INPUT_PATH  = r"D:\桌面\01视频素材\日常视频制作大类\江山奇迹\图片"   # 输入文件夹
    OUTPUT_PATH = r"D:\桌面\01视频素材\日常视频制作大类\江山奇迹\output"  # 输出文件夹
    TARGET_WIDTH  = 1152
    TARGET_HEIGHT = 1920
    # ----------------------------------------------------------------

    crop_center_images(INPUT_PATH, OUTPUT_PATH, TARGET_WIDTH, TARGET_HEIGHT)
