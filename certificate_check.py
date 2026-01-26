#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SSL 인증서 만료일 체크 및 Mattermost 알림
- 30일 남았을 때 1회 알림
- 20일 남았을 때 1회 알림
- 10일 이하부터는 매일 알림
"""

import ssl
import socket
import datetime
import json
import os
import sys
import requests
from dotenv import load_dotenv
from typing import Dict, List, Optional

# 환경 변수 로드
load_dotenv()


class CertificateChecker:
    """SSL 인증서 만료일 체크 및 알림 관리"""
    
    def __init__(self):
        """초기화"""
        pass
    
    def get_ssl_expiry_date(self, hostname: str, port: int = 443) -> Optional[datetime.datetime]:
        """
        SSL 인증서의 만료일을 가져옴
        
        Args:
            hostname: 확인할 호스트명
            port: SSL 포트 (기본값: 443)
            
        Returns:
            만료일 (datetime 객체) 또는 None (실패 시)
        """
        try:
            context = ssl.create_default_context()
            with socket.create_connection((hostname, port), timeout=10) as sock:
                with context.wrap_socket(sock, server_hostname=hostname) as ssock:
                    cert = ssock.getpeercert()
                    # notAfter 형식: 'Dec 31 23:59:59 2025 GMT'
                    expiry_date_str = cert['notAfter']
                    expiry_date = datetime.datetime.strptime(
                        expiry_date_str, '%b %d %H:%M:%S %Y %Z'
                    )
                    return expiry_date
        except Exception as e:
            print(f"인증서 확인 실패 ({hostname}): {e}")
            return None
    
    def get_days_until_expiry(self, hostname: str, port: int = 443) -> Optional[int]:
        """
        인증서 만료까지 남은 일수 계산
        
        Args:
            hostname: 확인할 호스트명
            port: SSL 포트
            
        Returns:
            남은 일수 또는 None (실패 시)
        """
        expiry_date = self.get_ssl_expiry_date(hostname, port)
        if expiry_date:
            now = datetime.datetime.now()
            delta = expiry_date - now
            return delta.days
        return None
    
    def should_notify(self, days_left: int) -> bool:
        """
        알림을 보내야 하는지 판단 (상태 저장 없이 일수만으로 판단)
        
        알림 규칙:
        - 30일 남았을 때: 알림
        - 20일 남았을 때: 알림
        - 10일 이하: 알림
        
        Args:
            days_left: 남은 일수
            
        Returns:
            알림 전송 여부
        """
        # 30일 알림
        if days_left == 30:
            return True
        
        # 20일 알림
        if days_left == 20:
            return True
        
        # 10일 이하: 알림
        if days_left <= 10:
            return True
        
        return False
    
    def send_mattermost_notification(
        self,
        webhook_url: str,
        hostname: str,
        days_left: int,
        expiry_date: datetime.datetime
    ) -> bool:
        """
        Mattermost로 알림 전송
        
        Args:
            webhook_url: Mattermost 웹훅 URL
            hostname: 호스트명
            days_left: 남은 일수
            expiry_date: 만료일
            
        Returns:
            전송 성공 여부
        """
        # 긴급도에 따른 이모지 및 색상
        if days_left <= 10:
            emoji = "🚨"
            color = "#FF0000"  # 빨강
            urgency = "긴급"
        elif days_left <= 20:
            emoji = "⚠️"
            color = "#FFA500"  # 주황
            urgency = "주의"
        else:
            emoji = "ℹ️"
            color = "#FFFF00"  # 노랑
            urgency = "알림"
        
        # Mattermost 메시지 구성
        message = {
            "text": f"{emoji} **SSL 인증서 만료 {urgency}**",
            "attachments": [
                {
                    "color": color,
                    "fields": [
                        {
                            "short": False,
                            "title": "도메인",
                            "value": hostname
                        },
                        {
                            "short": True,
                            "title": "남은 일수",
                            "value": f"**{days_left}일**"
                        },
                        {
                            "short": True,
                            "title": "만료일",
                            "value": expiry_date.strftime('%Y-%m-%d %H:%M:%S')
                        }
                    ]
                }
            ]
        }
        
        try:
            response = requests.post(
                webhook_url,
                json=message,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            response.raise_for_status()
            print(f"✓ Mattermost 알림 전송 성공: {hostname} ({days_left}일 남음)")
            return True
        except Exception as e:
            print(f"✗ Mattermost 알림 전송 실패: {e}")
            return False
    
    def check_certificate(
        self,
        hostname: str,
        webhook_url: str,
        port: int = 443,
        test_mode: bool = False,
        mock_days_left: int = None
    ) -> Dict:
        """
        인증서 체크 및 필요 시 알림 전송
        
        Args:
            hostname: 확인할 호스트명
            webhook_url: Mattermost 웹훅 URL
            port: SSL 포트
            test_mode: 테스트 모드 (True면 조건 무시하고 무조건 알림)
            mock_days_left: (테스트용) 남은 일수를 강제로 설정
            
        Returns:
            체크 결과 딕셔너리
        """
        print(f"\n=== {hostname} 인증서 체크 중... ===")
        
        # 만료일 확인
        expiry_date = self.get_ssl_expiry_date(hostname, port)
        if not expiry_date:
            return {
                'hostname': hostname,
                'status': 'error',
                'message': '인증서 확인 실패'
            }
        
        # 남은 일수 계산 (mock 값이 있으면 우선 사용)
        if mock_days_left is not None:
            days_left = mock_days_left
            print(f"만료일: {expiry_date.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"남은 일수: {days_left}일 [Mock 데이터]")
        else:
            days_left = self.get_days_until_expiry(hostname, port)
            print(f"만료일: {expiry_date.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"남은 일수: {days_left}일")
        
        if not webhook_url:
            print("→ webhook_url이 없어 알림 전송을 건너뜁니다.")
            return {
                'hostname': hostname,
                'status': 'success',
                'expiry_date': expiry_date.isoformat(),
                'days_left': days_left,
                'notification_sent': False
            }

        # 알림 전송 여부 판단
        if test_mode:
            # 테스트 모드에서만 무조건 알림 전송
            print(f"→ [테스트 모드] 무조건 알림 전송...")
            self.send_mattermost_notification(webhook_url, hostname, days_left, expiry_date)
            notification_sent = True
        elif self.should_notify(days_left):
            mode_info = f" [Mock: {mock_days_left}일]" if mock_days_left is not None else ""
            print(f"→ 알림 조건 충족{mode_info}, Mattermost로 알림 전송...")
            self.send_mattermost_notification(webhook_url, hostname, days_left, expiry_date)
            notification_sent = True
        else:
            mode_info = f" [Mock: {mock_days_left}일]" if mock_days_left is not None else ""
            print(f"→ 알림 조건 미충족{mode_info}, 알림 전송 안 함")
            notification_sent = False
        
        return {
            'hostname': hostname,
            'status': 'success',
            'expiry_date': expiry_date.isoformat(),
            'days_left': days_left,
            'notification_sent': notification_sent
        }
    
    def check_multiple_certificates(
        self,
        hosts: List[Dict],
        test_mode: bool = False,
        mock_days_left: int = None
    ) -> List[Dict]:
        """
        여러 호스트의 인증서 일괄 체크
        
        Args:
            hosts: 호스트 정보 리스트 [{'hostname': 'example.com', 'port': 443, 'webhook_url': '...'}, ...]
            test_mode: 테스트 모드 (True면 조건 무시하고 무조건 알림)
            mock_days_left: (테스트용) 남은 일수를 강제로 설정
            
        Returns:
            체크 결과 리스트
        """
        results = []
        for host_info in hosts:
            hostname = host_info.get('hostname')
            port = host_info.get('port', 443)
            webhook_url = host_info.get('webhook_url')
            
            if not hostname:
                continue
            
            if not webhook_url:
                print(f"경고: {hostname}에 대한 webhook_url이 없습니다. 건너뜁니다.")
                continue
            
            # https:// 자동 추가
            if not webhook_url.startswith('http://') and not webhook_url.startswith('https://'):
                webhook_url = f'https://{webhook_url}'
            
            result = self.check_certificate(hostname, webhook_url, port, test_mode, mock_days_left)
            results.append(result)
        
        return results


def send_mattermost_message(webhook_url: str, text: str, color: str = None, fields: List[Dict] = None) -> bool:
    """
    Mattermost로 메시지 전송 (범용)
    
    Args:
        webhook_url: Mattermost 웹훅 URL
        text: 메시지 텍스트
        color: (선택) 첨부 파일 색상 (예: "#FF0000", "#00FF00")
        fields: (선택) 필드 목록 [{"title": "...", "value": "...", "short": True/False}, ...]
        
    Returns:
        전송 성공 여부
    """
    try:
        # https:// 자동 추가
        if not webhook_url.startswith('http://') and not webhook_url.startswith('https://'):
            webhook_url = f'https://{webhook_url}'
        
        # 기본 메시지 구성
        message = {"text": text}
        
        # 첨부 파일이 있는 경우
        if color or fields:
            attachment = {}
            if color:
                attachment["color"] = color
            if fields:
                attachment["fields"] = fields
            message["attachments"] = [attachment]
        
        # Mattermost로 전송
        response = requests.post(
            webhook_url,
            json=message,
            headers={'Content-Type': 'application/json'},
            timeout=10
        )
        response.raise_for_status()
        print(f"✓ Mattermost 메시지 전송 성공")
        return True
        
    except Exception as e:
        print(f"✗ Mattermost 메시지 전송 실패: {e}")
        return False


def get_hosts_from_redis(redis_url: str, redis_token: str, key: str = "certificate_checking") -> List[Dict]:
    """
    Redis에서 체크할 호스트 목록을 가져옴
    
    Args:
        redis_url: Redis URL (예: https://xxx.upstash.io)
        redis_token: Redis Token
        key: Redis 키 이름
        
    Returns:
        호스트 목록 [{'hostname': 'example.com', 'port': 443, 'webhook_url': '...'}, ...]
    """
    try:
        # Upstash Redis REST API 방식으로 연결
        if redis_url.startswith('https://'):
            headers = {
                'Authorization': f'Bearer {redis_token}'
            }
            response = requests.get(
                f'{redis_url}/get/{key}',
                headers=headers,
                timeout=10
            )
            response.raise_for_status()
            
            result = response.json()
            
            if result.get('result'):
                raw_data = result['result']
                
                # JSON 파싱
                try:
                    data = json.loads(raw_data)
                    # 이중 인코딩된 경우 한 번 더 파싱
                    if isinstance(data, str):
                        data = json.loads(data)
                except json.JSONDecodeError as e:
                    print(f"✗ JSON 파싱 실패: {e}")
                    return []
                
                # 데이터 타입 검증
                if not isinstance(data, list):
                    print(f"✗ 잘못된 데이터 형식: 리스트가 아닙니다")
                    return []
                
                print(f"✓ Redis에서 호스트 목록을 성공적으로 가져왔습니다: {len(data)}개 호스트")
                print(f"  Redis 키: {key}")
                print(f"  호스트 목록:")
                
                # 각 호스트 정보 검증 및 https:// 자동 추가
                valid_hosts = []
                for i, host in enumerate(data, 1):
                    if isinstance(host, dict):
                        hostname = host.get('hostname', 'unknown')
                        port = host.get('port', 443)
                        webhook_url = host.get('webhook_url')
                        
                        # port가 숫자인지 확인
                        if isinstance(port, str):
                            try:
                                port = int(port)
                            except ValueError:
                                port = 443
                        
                        # webhook_url에 https:// 자동 추가
                        if webhook_url:
                            if not webhook_url.startswith('http://') and not webhook_url.startswith('https://'):
                                webhook_url = f'https://{webhook_url}'
                                print(f"    {i}. {hostname}:{port} (webhook: {webhook_url[:40]}...)")
                            else:
                                print(f"    {i}. {hostname}:{port} (webhook: 설정됨)")
                            valid_hosts.append({
                                'hostname': hostname,
                                'port': port,
                                'webhook_url': webhook_url
                            })
                        else:
                            print(f"    {i}. {hostname}:{port}")
                            valid_hosts.append({
                                'hostname': hostname,
                                'port': port
                            })
                    else:
                        print(f"    {i}. ✗ 잘못된 호스트 데이터")
                
                return valid_hosts if valid_hosts else []
            else:
                print(f"Redis 키 '{key}'에 데이터가 없습니다.")
                return []
    except Exception as e:
        print(f"✗ Redis에서 데이터 가져오기 실패: {e}")
        return []


def test_single_certificate(
    hostname: str,
    webhook_url: str,
    port: int = 443,
    test_mode: bool = False,
    mock_days_left: int = None
) -> Dict:
    """
    Redis 없이 단일 호스트의 인증서를 테스트용으로 체크

    Args:
        hostname: 확인할 호스트명
        webhook_url: Mattermost 웹훅 URL
        port: SSL 포트 (기본값: 443)
        test_mode: 테스트 모드 (True면 알림 조건 무시하고 무조건 전송)
        mock_days_left: (테스트용) 남은 일수를 강제로 설정

    Returns:
        체크 결과 딕셔너리
    """
    if webhook_url and not webhook_url.startswith('http://') and not webhook_url.startswith('https://'):
        webhook_url = f'https://{webhook_url}'

    checker = CertificateChecker()
    return checker.check_certificate(hostname, webhook_url, port, test_mode, mock_days_left)


def main(test_mode: bool = False, mock_days_left: int = None):
    """
    메인 함수
    
    Args:
        test_mode: 테스트 모드 (True면 알림 조건 무시하고 무조건 전송)
        mock_days_left: (테스트용) 남은 일수를 강제로 설정
    """
    # Redis에서 호스트 목록 가져오기
    redis_url = os.getenv('UPSTASH_REDIS_URL')
    redis_token = os.getenv('UPSTASH_REDIS_TOKEN')
    
    if not redis_url or not redis_token:
        print("\n오류: Redis 설정이 없습니다.")
        print("UPSTASH_REDIS_URL과 UPSTASH_REDIS_TOKEN을 .env 파일에 설정해주세요.")
        return
    
    print("\n" + "=" * 60)
    print("Redis에서 체크할 호스트 목록을 가져오는 중...")
    print("=" * 60)
    hosts_to_check = get_hosts_from_redis(redis_url, redis_token, 'certificate_checking')
    
    if not hosts_to_check:
        print("\n오류: Redis에서 호스트 목록을 가져오지 못했습니다.")
        print("Redis 데이터를 확인하거나 setup_redis_certificate_data.py를 실행해주세요.")
        return
    
    # 인증서 체커 생성
    checker = CertificateChecker()
    
    # 인증서 일괄 체크
    print("\n" + "=" * 60)
    if test_mode:
        print("SSL 인증서 만료일 체크 시작 [테스트 모드]")
        print("⚠️  알림 조건과 관계없이 모든 호스트에 대해 알림을 전송합니다.")
    else:
        print("SSL 인증서 만료일 체크 시작")
    
    if mock_days_left is not None:
        print(f"🧪 Mock 데이터 사용: 남은 일수를 {mock_days_left}일로 가정합니다.")
    print("=" * 60)
    
    results = checker.check_multiple_certificates(hosts_to_check, test_mode, mock_days_left)
    
    # 결과 요약
    print("\n" + "=" * 60)
    print("체크 완료 요약")
    print("=" * 60)
    
    for result in results:
        if result['status'] == 'success':
            print(f"✓ {result['hostname']}: {result['days_left']}일 남음 "
                  f"(알림: {'전송됨' if result['notification_sent'] else '전송 안 함'})")
        else:
            print(f"✗ {result['hostname']}: {result['message']}")


if __name__ == '__main__':
    # 명령줄 인자 파싱
    test_mode = '--test' in sys.argv or '-t' in sys.argv
    
    # --mock-days=19 형식으로 남은 일수 설정
    mock_days_left = None
    for arg in sys.argv[1:]:
        if arg.startswith('--mock-days='):
            try:
                mock_days_left = int(arg.split('=')[1])
            except ValueError:
                print(f"경고: 잘못된 --mock-days 값: {arg}")
    
    main(test_mode, mock_days_left)

    # result = test_single_certificate(
    #     hostname="yyo.co.kr",
    #     port=443,
    #     webhook_url="",
    #     test_mode=True,          # 알림 조건 무시하고 전송
    #     mock_days_left=15        # 테스트용 남은 일수
    # )
    # print(result)
