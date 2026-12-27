#!/usr/bin/env python3
"""HICC 개인과제 공개 검증 스크립트. Python 3.9+ 표준 라이브러리만 사용합니다.
- 임의의 테스트 기사 1개를 생성하고, 검증 후 삭제합니다.
- 검증 중 오류가 나면 데이터가 남을 수 있으니 개발 DB에 실행하세요.
- 서버 재시작 후 저장 유지 여부는 수동으로 검증하세요.
"""
import json
import os
import sys
import uuid
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from datetime import datetime

BASE = os.environ.get('BASE_URL', 'http://localhost:8080').rstrip('/')
CHECKS = 0

def ensure(condition, message):
    global CHECKS
    if not condition:
        raise AssertionError(message)
    CHECKS += 1

def request(method, path, payload=None):
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8') if payload is not None else None
    headers = {'Accept': 'application/json'}
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urlopen(req, timeout=8) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw.decode('utf-8')) if raw else None
    except HTTPError as e:
        raw = e.read()
        try:
            body = json.loads(raw.decode('utf-8')) if raw else None
        except (ValueError, UnicodeError):
            body = None
        return e.code, body

def is_datetime(s):
    if not isinstance(s, str):
        return False
    try:
        datetime.fromisoformat(s.replace('Z', '+00:00'))
        return True
    except ValueError:
        return False

def article_valid(o):
    fields = ('id', 'title', 'content', 'author', 'category', 'createdAt', 'updatedAt')
    return isinstance(o, dict) and all(k in o for k in fields) and isinstance(o['id'], int) and o['id'] > 0 and is_datetime(o['createdAt']) and is_datetime(o['updatedAt'])

def main():
    marker = 'hicc-' + uuid.uuid4().hex[:12]
    created_id = None
    try:
        status, body = request('GET','/api/articles')
        ensure(status == 200, 'GET 목록: 200이 아닙니다')
        ensure(isinstance(body,dict) and isinstance(body.get('articles'),list) and isinstance(body.get('total'),int), '목록 응답 구조가 잘못되었습니다')
        ensure(body['total'] == len(body['articles']), 'total과 목록 길이가 다릅니다')
        ensure(all(article_valid(a) for a in body['articles']), '목록 기사 필드 또는 날짜 형식이 잘못되었습니다')
        ensure(all(body['articles'][i]['id'] > body['articles'][i+1]['id'] for i in range(len(body['articles'])-1)), '목록 ID 내림차순이 아닙니다')

        payload={'title':marker+' 첫 기사','content':'개인과제 자동 검증용 기사입니다.','author':'HICC Test','category':'TECH'}
        status, body=request('POST','/api/articles',payload)
        ensure(status == 201, 'POST 생성: 201이 아닙니다')
        ensure(article_valid(body), 'POST 응답에 필수 필드 또는 날짜 형식이 없습니다')
        ensure(all(body.get(k) == v for k,v in payload.items()), 'POST 내용이 요청과 다릅니다')
        created_id=body['id']
        before_created_at=body['createdAt']

        status,body=request('GET',f'/api/articles/{created_id}')
        ensure(status == 200, 'GET 단건: 200이 아닙니다')
        ensure(isinstance(body,dict) and body.get('title') == payload['title'], 'GET 단건 결과가 생성 데이터와 다릅니다')

        status,body=request('GET','/api/articles')
        ensure(status == 200 and any(a['id']==created_id for a in body.get('articles',[])), 'GET 목록에서 생성 기사를 찾을 수 없습니다')

        updated={'title':marker+' 수정 기사','content':'본문 변경','author':'HICC Test','category':'CULTURE'}
        status,body=request('PUT',f'/api/articles/{created_id}',updated)
        ensure(status==200, 'PUT 수정: 200이 아닙니다')
        ensure(article_valid(body) and all(body.get(k)==v for k,v in updated.items()), 'PUT 응답이 변경 내용을 반영하지 않습니다')
        ensure(body.get('createdAt') == before_created_at, 'PUT 후 createdAt은 유지되어야 합니다')
        ensure(datetime.fromisoformat(body['updatedAt'].replace('Z','+00:00')) >= datetime.fromisoformat(before_created_at.replace('Z','+00:00')), 'updatedAt이 올바르지 않습니다')

        bad={'title':' ','content':'본문','author':'HICC Test','category':'TECH'}
        status,body=request('POST','/api/articles',bad)
        ensure(status == 400, '공백 제목이 400으로 거부되지 않습니다')
        ensure(isinstance(body,dict) and body.get('error') == 'VALIDATION_ERROR', '검증 실패 오류 응답 형식이 다릅니다')

        status,body=request('GET',f'/api/articles/{created_id + 1000000000}')
        ensure(status == 404, '없는 ID 조회가 404가 아닙니다')
        ensure(isinstance(body,dict) and body.get('error') == 'ARTICLE_NOT_FOUND', '미존재 기사 오류 응답 형식이 다릅니다')

        status,body=request('DELETE',f'/api/articles/{created_id}')
        ensure(status==204 and body is None, 'DELETE는 204와 빈 본문을 반환해야 합니다')
        deleted_id=created_id
        created_id=None
        status,body=request('GET',f'/api/articles/{deleted_id}')
        ensure(status==404, 'DELETE 후 단건 조회가 404가 아닙니다')
        print(f'[통과] 간이 자동 검증 {CHECKS}개 조건. 서버 재시작 후 데이터 유지 여부는 별도로 확인하세요.')
        return 0
    except (AssertionError,URLError,ValueError,KeyError,TypeError) as exc:
        print(f'[실패] {exc}')
        print(f'대상 서버: {BASE}')
        return 1
    finally:
        if created_id is not None:
            try:
                status,_=request('DELETE',f'/api/articles/{created_id}')
                print(f'[정리] 테스트 기사({created_id}) 삭제 요청: HTTP {status}')
            except Exception:
                print(f'[주의] 테스트 기사({created_id}) 삭제에 실패했습니다. 직접 삭제하세요.')

if __name__=='__main__':
    sys.exit(main())
