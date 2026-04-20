# -*- coding: utf-8 -*-
import sys
import os
import cv2
import numpy as np
import base64

from image_processor import enhance_multiple_images_to_pdf, get_scanned_preview 

from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QListWidget, QPushButton, QMessageBox, QAbstractItemView, QListWidgetItem,
                             QScrollArea)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QPixmap, QImage

# -------------------------------------------------------------
# [결정적 마법 1] 컴퓨터 바탕화면에 예쁜 V 체크 마크 그림 숨겨두기
# 파이썬 내장 버그를 없애기 위해 실행 시 사진 파일을 임시 생성합니다.
# -------------------------------------------------------------
def create_check_icon():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    icon_path = os.path.join(base_dir, "check_v.png")
    
    # Base64로 압축된 순수한 '하얀색 V 체크' 투명 이미지 데이터
    png_data = b'iVBORw0KGgoAAAANSUhEUgAAABQAAAAUCAYAAACNiR0NAAAAXElEQVR4nO3UURIAEAgE0Or+d14HsEvSH/0YI69BwwFYZ0SrZh8sBDofBQyNS2yaV0DWuL4DUcEUSO8mgzFQISmMgSwpjakjy+TMehxu2hWzVdu4GMvgMWZvfl8D7KwSJaELqh0AAAAASUVORK5CYII='
    
    # 파일이 없으면 새로 씁니다
    if not os.path.exists(icon_path):
        with open(icon_path, 'wb') as f:
            f.write(base64.b64decode(png_data))
    return icon_path

icon_file = create_check_icon()
# 폴더 경로의 빗금(\)을 슬래시(/)로 바꿔줘야 디자인 코드에서 인식 에러가 안 납니다.
icon_url = icon_file.replace('\\', '/')


class DragDropList(QListWidget):
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        # 이제 그냥 V 체크박스로만 다룰 것이라, 바탕의 파란색 하이라이트 선택 기능은 끕니다.
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFont(QFont("Malgun Gothic", 11))
        
        # [결정적 마법 2] 위에서 만든 실제 PNG 이미지 파일(check_v.png)을 바탕화면에서 불러와 씁니다!
        # 이제 [초록바탕 + 흰색 V]가 실패 없이 무조건 100% 영롱하게 나타납니다.
        self.setStyleSheet(f"""
            QListWidget {{
                border: 2px dashed #aaa;
                border-radius: 5px;
                background-color: #f8f9fa;
                padding: 10px;
                outline: none;
            }}
            QListWidget::item {{
                padding: 5px;
                border-bottom: 1px solid #ddd;
            }}
            QListWidget::indicator {{
                width: 22px;
                height: 22px;
                border: 2px solid #bbb;
                border-radius: 4px;
                background-color: white;
                margin-right: 8px;
            }}
            QListWidget::indicator:checked {{
                background-color: #4CAF50;
                border: 2px solid #4CAF50;
                image: url('{icon_url}');
            }}
        """)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        pass

    def dropEvent(self, event):
        event.accept()
        urls = event.mimeData().urls()
        valid_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.webp']
        
        for url in urls:
            file_path = url.toLocalFile()
            _, ext = os.path.splitext(file_path.lower())
            
            if ext in valid_extensions:
                items_text = [self.item(i).toolTip() for i in range(self.count())]
                if file_path not in items_text:
                    file_name = os.path.basename(file_path)
                    
                    new_item = QListWidgetItem(file_name)
                    # [요청 반영] 올리자마자 맘대로 스캔되지 않게 기본 V 체크를 "해제(빈칸)" 해둡니다!
                    new_item.setCheckState(Qt.CheckState.Unchecked)
                    new_item.setToolTip(file_path)
                    
                    self.addItem(new_item)


class ScanApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("스캔 마법사 3.5 - 다중 PDF 스캔 결과 미리보기 버전")
        self.resize(1200, 900)
        
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # ----------------------------------------------------
        # [왼쪽] 1/3 영역 (리스트 + 컨트롤 패널)
        # ----------------------------------------------------
        left_layout = QVBoxLayout()
        
        info_label = QLabel("사진을 드래그하여 올리고,\n'스캔할 사진'에 체크(V) 해보세요!\n(오른쪽에 스캔 결과가 미리 뜹니다)")
        info_label.setFont(QFont("Malgun Gothic", 12, QFont.Weight.Bold))
        info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info_label.setStyleSheet("color: #333; margin-bottom: 10px;")
        
        left_layout.addWidget(info_label)
        
        self.list_widget = DragDropList()
        # [눈호강 로직 연결] 학생분이 리스트 항목에 V 체크를 켜거나 끌 때마다 뷰어를 작동시킵니다.
        self.list_widget.itemChanged.connect(self.update_viewer)
        left_layout.addWidget(self.list_widget)
        
        button_layout = QHBoxLayout()
        
        self.clear_btn = QPushButton("목록 비우기")
        self.clear_btn.setMinimumHeight(45)
        self.clear_btn.setStyleSheet("background-color: #f44336; color: white; font-weight: bold; border-radius: 5px; font-size: 15px;")
        self.clear_btn.clicked.connect(self.clear_list)
        button_layout.addWidget(self.clear_btn)
        
        self.scan_btn = QPushButton("✅ 저 모습 그대로 스캔 생성")
        self.scan_btn.setMinimumHeight(45)
        self.scan_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; border-radius: 5px; font-size: 15px;")
        self.scan_btn.clicked.connect(self.start_scan)
        button_layout.addWidget(self.scan_btn)
        
        left_layout.addLayout(button_layout)
        
        # ----------------------------------------------------
        # [오른쪽] 2/3 영역 (무한 팽창 버그 해결을 위한 스크롤 뷰어)
        # ----------------------------------------------------
        
        # [요청 반영] 마우스로 쭉쭉 내릴 수 있는 안전한 그릇(스크롤 캔버스) 준비!
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True) # 내부 그림들이 창 크기에 맞게 채워지게 합니다.
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                background-color: #333333; /* 요청하신 다크 그레이 유지 */
                border: none;
                border-radius: 10px;
            }
        """)
        
        # 그릇 안에 들어가는 도화지
        self.viewer_container = QWidget()
        self.viewer_container.setStyleSheet("background-color: #2b2b2b;")
        # 여러장의 사진을 세로로 차곡차곡 쌓아줄 레이아웃
        self.viewer_layout = QVBoxLayout(self.viewer_container)
        self.viewer_layout.setSpacing(30) # 사진들 사이사이 넓게 띄어주기
        self.viewer_layout.setContentsMargins(20, 20, 20, 20)
        
        # 도화지를 스크롤 영역에 합체
        self.scroll_area.setWidget(self.viewer_container)
        
        # 아무것도 안 체크했을 때 뜨는 첫 환영 메시지
        self.info_default_label = QLabel("왼쪽 목록에서 사진에 V 체크하시면\n여기에 '하얗게 스캔 완료된 모습'이\n순서대로 길게 쭈욱~ 펼쳐집니다! ✨")
        self.info_default_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.info_default_label.setFont(QFont("Malgun Gothic", 15))
        self.info_default_label.setStyleSheet("color: #aaaaaa;")
        self.viewer_layout.addWidget(self.info_default_label)
        
        # 비율 셋팅 (1 대 2)
        main_layout.addLayout(left_layout, 1)
        main_layout.addWidget(self.scroll_area, 2)
        
        self.setLayout(main_layout)
        
        # 버벅임(로딩 렉)을 없애기 위한 컴퓨터 뇌 안의 기억 저장소 (캐시)
        self.preview_cache = {}

    def update_viewer(self):
        """[핵심] 리스트 창의 V 표시가 바뀔 때마다 실행되어, 선택된 사진들을 미리 스캔 처리해 우측에 쌓아 보여줍니다."""
        # 1. 뷰어 안의 옛날 그림이나 글씨들을 모조리 지워서 새 도화지로 만듭니다!
        for i in reversed(range(self.viewer_layout.count())):
            widget = self.viewer_layout.itemAt(i).widget()
            if widget is not None:
                widget.setParent(None)
                
        # 2. V 체크가 되어있는 녀석들의 멱살만 끌고 옵니다.
        checked_items = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                checked_items.append(item)
                
        # 3. 만약 아무것도 V 표시가 안 되어 있다면, 원래의 회색 안내 글귀로 덮습니다.
        if not checked_items:
            # 뷰어 초기화
            self.viewer_layout.addWidget(self.info_default_label)
            self.info_default_label.show()
            return
            
        self.info_default_label.hide() # 그림을 넣을 땐 방해되지 않게 글귀 숨김
            
        # 4. 체크된 아이템마다 스캔 엔진을 돌려서 도화지에 하나하나 액자를 걸어둡니다.
        for idx, item in enumerate(checked_items):
            file_path = item.toolTip()
            
            # 한 번 스캔 연산을 한 사진은 렉 안 걸리게 저장소(cache)에서 1초만에 바로 꺼내옵니다!
            if file_path not in self.preview_cache:
                cv_img = get_scanned_preview(file_path) # 엔진 돌리기 삐리릭!
                if cv_img is not None: # 파이썬 그림 언어(OpenCV)를 화면 그림 언어(Qt)로 통역합니다
                    rgb_img = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
                    h, w, c = rgb_img.shape
                    q_img = QImage(rgb_img.data, w, h, c * w, QImage.Format.Format_RGB888)
                    pixmap = QPixmap.fromImage(q_img)
                    self.preview_cache[file_path] = pixmap # 기억 저장소 유지
                else:
                    continue
            
            pixmap = self.preview_cache[file_path]
            
            # 사진 액자(라벨) 생성 
            pic_label = QLabel()
            pic_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            # [버그 박멸] 사진 원본 크기로 냅다 넣지 않고, 이 스크롤 창 가로 너비에 딱 맞게 줄임! 
            # (이렇게 하면 무한 팽창 버그가 절대 안 일어납니다)
            target_width = self.scroll_area.viewport().width() - 40 
            if target_width < 100:
                target_width = 400
                
            scaled_pixmap = pixmap.scaledToWidth(target_width, Qt.TransformationMode.SmoothTransformation)
            pic_label.setPixmap(scaled_pixmap)
            
            # 사진 위에 멋지게 순서(번호)와 이름을 새겨줍니다
            title_label = QLabel(f"📄 미리보기 {idx+1}. {item.text()}")
            title_label.setFont(QFont("Malgun Gothic", 12, QFont.Weight.Bold))
            title_label.setStyleSheet("color: white; margin-top: 20px; background: transparent;")
            
            # 완성된 부품을 도화지 레이아웃 위에 순서대로 꽂습니다.
            self.viewer_layout.addWidget(title_label)
            self.viewer_layout.addWidget(pic_label)
            
        # 세로로 가득 채워지지 않고 남는 빈 공간이 보기 안 좋게 늘려지는 걸 막아주는 탄성 용수철(스프링) 추가
        self.viewer_layout.addStretch()

    def resizeEvent(self, event):
        """학생분이 마우스로 앱 창 크기를 줄이거나 키울 때 무조건 호출되는 방어막 조치입니다!"""
        super().resizeEvent(event)
        # 창 크기가 바뀌면 "스크롤 공간(도화지)" 넓이도 달라지니까
        # 그림들의 사이즈를 달라진 창에 맞춰 다시 예쁘게 그리고 빈틈을 막습니다!
        self.update_viewer()

    def clear_list(self):
        self.list_widget.clear()
        self.preview_cache.clear() # 기억 저장소도 치매 싹쓸이!
        self.update_viewer() # 지웠으니 뷰어도 텅텅 비우게 반응

    def start_scan(self):
        selected_items = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                selected_items.append(item)
        
        if not selected_items:
            QMessageBox.warning(self, "잠깐!", "목록에서 스캔할 사진을 선택(✅ 체크)해 주세요.")
            return
            
        image_paths = [item.toolTip() for item in selected_items]
        
        self.scan_btn.setText("PDF 생성 중... 잠시만요!")
        self.scan_btn.setEnabled(False) 
        QApplication.processEvents()
        
        # PDF 변환 엔진!
        success, result_message = enhance_multiple_images_to_pdf(image_paths)
        
        self.scan_btn.setText("✅ 저 모습 그대로 스캔 생성")
        self.scan_btn.setEnabled(True)  
        
        if success:
            QMessageBox.information(self, "성공!", f"최종 PDF 파일이 성공적으로 완성되었습니다!!\n\n저장 위치:\n{result_message}")
        else:
            QMessageBox.critical(self, "오류", f"스캔에 실패했습니다.\n이유: {result_message}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ScanApp()
    window.show()
    sys.exit(app.exec())
