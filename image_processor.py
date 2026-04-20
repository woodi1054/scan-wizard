# -*- coding: utf-8 -*-
import cv2
import numpy as np
import img2pdf
import os

def enhance_multiple_images_to_pdf(image_paths):
    """
    여러 장의 이미지를 보정하여 하나의 PDF로 묶는 함수입니다.
    """
    if not image_paths:
        return False, "선택된 이미지가 없습니다."

    first_path = image_paths[0]
    folder_path = os.path.dirname(first_path)
    file_name = os.path.basename(first_path)
    name_only, _ = os.path.splitext(file_name)
    
    if len(image_paths) == 1:
        pdf_name = f"{name_only}_스캔본.pdf"
    else:
        pdf_name = f"{name_only}_외_{len(image_paths)-1}장_스캔본.pdf"
        
    pdf_path = os.path.join(folder_path, pdf_name)

    temp_files = [] 

    for i, img_path in enumerate(image_paths):
        image_array = np.fromfile(img_path, np.uint8)
        img = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

        if img is None:
            print(f"이미지 {img_path}를 불러오지 못해 건너뜁니다.")
            continue

        bg = cv2.GaussianBlur(img, (81, 81), 0)
        scanned_img = cv2.divide(img, bg, scale=255)

        kernel = np.array([[ 0, -1,  0], 
                           [-1,  5, -1], 
                           [ 0, -1,  0]])
        scanned_img = cv2.filter2D(scanned_img, -1, kernel)

        temp_jpg_path = os.path.join(folder_path, f"temp_scanned_{i}.jpg")
        
        _, encoded_img = cv2.imencode(".jpg", scanned_img, [int(cv2.IMWRITE_JPEG_QUALITY), 100])
        with open(temp_jpg_path, "wb") as f:
            encoded_img.tofile(f)
            
        temp_files.append(temp_jpg_path)

    if temp_files:
        with open(pdf_path, "wb") as f:
            pdf_bytes = img2pdf.convert(temp_files)
            f.write(pdf_bytes)

        for temp_file in temp_files:
            if os.path.exists(temp_file):
                os.remove(temp_file)
                
        return True, pdf_path
    else:
        return False, "변환할 수 있는 이미지가 없었습니다."


def get_scanned_preview(image_path):
    """
    [핵심 추가] UI의 미리보기 뷰어에 띄워줄 '실제가 될 스캔본 모습'을 빠르게 연산하여 반환합니다.
    """
    image_array = np.fromfile(image_path, np.uint8)
    img = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if img is None:
        return None

    # 스캔 보정 로직 (메인과 동일)
    bg = cv2.GaussianBlur(img, (81, 81), 0)
    scanned_img = cv2.divide(img, bg, scale=255)

    kernel = np.array([[ 0, -1,  0], 
                       [-1,  5, -1], 
                       [ 0, -1,  0]])
    scanned_img = cv2.filter2D(scanned_img, -1, kernel)
    
    return scanned_img

if __name__ == "__main__":
    print("다중 이미지 변환 및 미리보기 엔진 정상 작동")
