# SSL 인증서 만료 체크 시스템

SSL 인증서의 만료일을 자동으로 체크하고 만료 임박 시 Mattermost로 알림을 보내는 시스템입니다.

## 주요 기능

- 여러 도메인의 SSL 인증서 만료일 자동 체크
- 만료 임박 시 단계별 Mattermost 알림
- Redis 기반 설정 관리
- GitHub Actions를 통한 자동 실행
- Mock 모드를 통한 테스트 기능

## 알림 규칙

- **30일 남았을 때**: 1회 알림 (노랑색)
- **20일 남았을 때**: 1회 알림 (주황색)
- **10일 이하**: 매일 알림 (빨간색, 긴급)

## 설정 방법

### 1. 환경 변수 설정

`.env` 파일을 생성하고 다음 내용을 추가합니다:

```env
# Redis 설정 (필수)
UPSTASH_REDIS_URL=https://your-redis.upstash.io
UPSTASH_REDIS_TOKEN=your-redis-token
```

### 2. Redis 데이터 설정

Redis에 체크할 인증서 목록을 저장해야 합니다.

#### Redis 키: `certificate_checking`

**데이터 형식 (JSON 배열):**

```json
[
  {
    "hostname": "example.com",
    "port": 443,
    "webhook_url": "https://chat.example.com/hooks/your-webhook-id"
  },
  {
    "hostname": "api.example.com",
    "port": 443,
    "webhook_url": "https://chat.example.com/hooks/another-webhook-id"
  },
  {
    "hostname": "subdomain.example.com",
    "port": 8443,
    "webhook_url": "chat.example.com/hooks/webhook-id"
  }
]
```

**필드 설명:**

- `hostname` (필수): 체크할 도메인
- `port` (선택): SSL 포트 번호 (기본값: 443)
- `webhook_url` (필수): Mattermost 웹훅 URL
  - `https://` 없이 입력해도 자동으로 추가됩니다

#### Redis 데이터 설정 방법

**방법 1: 헬퍼 스크립트 사용**

`setup_redis_certificate_data.py` 파일을 수정하여 호스트 목록을 설정한 후 실행:

```python
hosts = [
    {'hostname': 'example.com', 'port': 443, 'webhook_url': 'https://chat.example.com/hooks/xxx'},
    {'hostname': 'api.example.com', 'port': 443, 'webhook_url': 'https://chat.example.com/hooks/yyy'},
]
```

```bash
python setup_redis_certificate_data.py
```

**방법 2: Upstash Console에서 직접 설정**

1. [Upstash Console](https://console.upstash.com/)에 로그인
2. Redis 데이터베이스 선택
3. Data Browser로 이동
4. 새 키 생성:
   - Key: `certificate_checking`
   - Value: 위의 JSON 배열 복사하여 붙여넣기

**방법 3: Redis CLI 사용**

```bash
redis-cli -u redis://default:your-token@your-redis.upstash.io:6379
SET certificate_checking '[{"hostname":"example.com","port":443,"webhook_url":"https://chat.example.com/hooks/xxx"}]'
```

### 3. 의존성 설치

```bash
pip install -r requirements.txt
```

## 사용 방법

### 로컬 실행

**일반 실행 (실제 인증서 체크):**

```bash
python certificate_check.py
```

**테스트 모드 (조건 무시하고 무조건 알림 전송):**

```bash
python certificate_check.py --test
```

**Mock 모드 (특정 일수로 가정하여 테스트):**

```bash
# 30일 남은 상황 테스트
python certificate_check.py --mock-days=30

# 20일 남은 상황 테스트
python certificate_check.py --mock-days=20

# 5일 남은 상황 테스트 (긴급)
python certificate_check.py --mock-days=5
```

### GitHub Actions 자동 실행

1. GitHub Repository Settings → Secrets and variables → Actions
2. 다음 Secrets 추가:

   - `UPSTASH_REDIS_URL`: Redis URL
   - `UPSTASH_REDIS_TOKEN`: Redis Token

3. 자동 실행:
   - 매일 오전 9시(한국시간) 자동 실행
   - Actions 탭에서 수동 실행 가능

## 프로젝트 구조

```
.
├── certificate_check.py              # 메인 스크립트
├── setup_redis_certificate_data.py   # Redis 데이터 설정 헬퍼
├── requirements.txt                  # Python 의존성
├── .env                              # 환경 변수 (gitignore)
├── .env.example                      # 환경 변수 템플릿
└── .github/
    └── workflows/
        └── certificate-check.yml     # GitHub Actions 워크플로우
```

## 의존성

- `python-dotenv`: 환경 변수 관리
- `requests`: HTTP 요청 및 Redis REST API

## Redis 데이터 구조

### `certificate_checking` 키

체크할 호스트 목록을 저장합니다.

**예시:**

```json
[
  {
    "hostname": "example.com",
    "port": 443,
    "webhook_url": "https://mattermost.example.com/hooks/abc123"
  },
  {
    "hostname": "shop.example.com",
    "port": 443,
    "webhook_url": "https://mattermost.example.com/hooks/def456"
  },
  {
    "hostname": "secure.example.com",
    "port": 8443,
    "webhook_url": "mattermost.example.com/hooks/ghi789"
  }
]
```

## Mattermost 알림 예시

### 30일 알림 (노랑)

```
ℹ️ SSL 인증서 만료 알림

도메인: example.com
남은 일수: 30일
만료일: 2026-02-10 23:59:59
```

### 20일 알림 (주황)

```
⚠️ SSL 인증서 만료 주의

도메인: example.com
남은 일수: 20일
만료일: 2026-02-10 23:59:59
```

### 10일 이하 알림 (빨강)

```
🚨 SSL 인증서 만료 긴급

도메인: example.com
남은 일수: 5일
만료일: 2026-02-10 23:59:59
```

## 문제 해결

### Redis 연결 실패

```bash
# Redis 설정 확인
echo $UPSTASH_REDIS_URL
echo $UPSTASH_REDIS_TOKEN

# .env 파일 확인
cat .env
```

### 호스트 목록이 비어있음

```bash
# Redis 데이터 확인
python setup_redis_certificate_data.py
```

### 인증서 확인 실패

- 방화벽에서 443 포트가 열려있는지 확인
- 도메인 이름이 정확한지 확인
- SSL/TLS가 활성화되어 있는지 확인

## 주의사항

- 같은 날 여러 번 실행하면 알림이 중복 전송될 수 있습니다
- Mock 모드나 테스트 모드는 로컬 테스트용입니다
- GitHub Actions에서는 일반 모드로만 실행됩니다
- 각 호스트마다 별도의 webhook_url을 지정할 수 있습니다

## 라이선스

MIT License
