import os
import subprocess
from pathlib import Path


def batch_process_video_brightness(input_dir, output_dir, brightness=0.08, contrast=1.1, saturation=1.1):
    """
    针对该视频特质优化的批量亮度调整脚本

    :param input_dir: 输入文件夹路径
    :param output_dir: 输出文件夹路径
    :param brightness: 亮度 (-1.0 到 1.0), 推荐 0.05-0.1 提亮
    :param contrast: 对比度 (0.0 到 10.0), 推荐 1.1 增加通透度
    :param saturation: 饱和度 (0.0 到 10.0), 推荐 1.1 让肤色更红润
    """

    # 初始化路径
    input_path = Path(input_dir)
    output_path = Path(output_dir)

    # 如果输出文件夹不存在则创建
    if not output_path.exists():
        output_path.mkdir(parents=True)
        print(f"已创建输出目录: {output_dir}")

    # 获取文件夹内所有视频文件
    extensions = ('.mp4', '.mov', '.m4v', '.mkv')
    video_files = [f for f in input_path.iterdir() if f.suffix.lower() in extensions]

    if not video_files:
        print("错误：在输入文件夹中未找到视频文件。")
        return

    print(f"找到 {len(video_files)} 个视频，开始优化处理...")

    for video in video_files:
        output_file = output_path / f"optimized_{video.name}"

        print(f"正在处理: {video.name} ...")

        # 构建 FFmpeg 命令
        # eq 滤镜同时控制亮度、对比度、饱和度
        # -c:a copy 保持音频质量且加快处理速度
        command = [
            'ffmpeg',
            '-y',
            '-i', str(video),
            '-vf', f"eq=brightness={brightness}:contrast={contrast}:saturation={saturation}",
            '-c:v', 'libx264',
            '-preset', 'medium',  # 平衡速度与画质
            '-crf', '20',  # 高画质设定
            '-c:a', 'copy',
            str(output_file)
        ]

        try:
            # 执行命令
            subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            print(f"✅ 处理成功: {output_file.name}")
        except subprocess.CalledProcessError as e:
            print(f"❌ 处理失败: {video.name}")
            print(f"错误日志: {e.stderr.decode()}")

    print("\n✨ 所有任务已处理完成！")


if __name__ == "__main__":
    # ==================== 用户自定义配置区 ==================
    # 请在这里填入您的文件夹路径
    MY_INPUT_FOLDER = r"Z:\火牛商家素材\浏阳道达尔加油站\金钩加油站素材12.3号\站内环境"  # 原始视频存放地
    MY_OUTPUT_FOLDER = r"Z:\火牛商家素材\浏阳道达尔加油站\金钩加油站素材12.3号\站内环境-调色后"  # 优化后视频存放地

    # 基于您视频解析出的最优值
    SET_BRIGHTNESS = 0.1  # 提亮约 8%
    SET_CONTRAST = 1.1  # 增加 10% 对比度，让画面更清爽
    SET_SATURATION = 1.1 # 增加 10% 饱和度，让肤色更健康
    # =========================================================

    batch_process_video_brightness(
        MY_INPUT_FOLDER,
        MY_OUTPUT_FOLDER,
        SET_BRIGHTNESS,
        SET_CONTRAST,
        SET_SATURATION
    )