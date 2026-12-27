# 뉴스 기사 관리 REST API

뉴스 기사를 생성, 조회, 수정, 삭제하는 서버입니다.

- 언어와 프레임워크: Python 3.13, FastAPI
- 데이터베이스: SQLite

## 설치와 실행 (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\fastapi dev main.py --port 8080
```

## 데이터베이스

서버를 처음 켤 때 `news.db` 파일과 `articles` 표가 자동으로
만들어집니다. 서버를 다시 켜도 기사는 유지됩니다.

## 테스트

서버를 켠 상태에서 다른 터미널에 입력합니다.

```powershell
python test_api.py
```

실행 결과는 `test_result.txt`에 있습니다.