import json
import time
import urllib.parse
from playwright.sync_api import sync_playwright

# 분석 설정을 위한 전역 변수
TARGET_KEYWORD = "맥북"  # 이 단어가 포함된 데이터만 '핵심 API'로 간주

analysis_report = {
    "url": "",
    "tech_stack": [],
    "api_sources": [],      # 모든 API
    "key_data_sources": [], # 키워드가 발견된 알짜배기 API
    "strategy_guide": ""
}

def auto_scroll(page):
    print("⬇️  [Action] 데이터 추가 로딩을 위해 스크롤을 내립니다...")
    for _ in range(3):
        page.mouse.wheel(0, 1500)
        time.sleep(1.5)

def analyze_tech_stack(page):
    print("🛠️  [Analysis] 프론트엔드 기술 스택 감지 중...")
    detected = set()
    
    # 런타임 변수 체크리스트
    checks = {
        "Next.js": "window.__NEXT_DATA__",
        "React": "window.React || document.querySelector('[data-reactroot]')",
        "Vue.js": "window.Vue || document.querySelector('[data-v-app]')",
        "Nuxt.js": "window.__NUXT__",
        "Redux": "window.__REDUX_DEVTOOLS_EXTENSION__",
        "Apollo (GraphQL)": "window.__APOLLO_STATE__",
        "jQuery": "window.jQuery",
        "GTM (Tag Manager)": "window.google_tag_manager"
    }

    for tech, expr in checks.items():
        try:
            if page.evaluate(f"!!({expr})"):
                detected.add(tech)
        except: pass
    
    return list(detected)

def run_meta_analyzer():
    print(f" Meta-Crawler: 크롬(Port 9222)에 연결 시도... (Target Keyword: {TARGET_KEYWORD})")

    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
        except Exception as e:
            print("연결 실패! 터미널에서 크롬을 디버깅 모드로 실행했나요?")
            return

        context = browser.contexts[0]
        page = context.pages[0] 
        analysis_report["url"] = page.url
        print(f"Analyzing: {page.url}")

        # ---------------------------------------------------------
        # [핵심] 네트워크 스니퍼 (Request & Response 모두 캡처)
        # ---------------------------------------------------------
        def handle_response(response):
            try:
                # JSON 응답만 필터링
                if "application/json" in response.headers.get("content-type", ""):
                    request = response.request
                    url = response.url
                    
                    # 광고/로그성 데이터 제외 (노이즈 필터링)
                    if any(x in url for x in ["nelo", "veta", "log", "ad"]): return

                    # Response Body 가져오기
                    data = response.json()
                    data_str = json.dumps(data, ensure_ascii=False)
                    
                    # Request Payload (POST 데이터) 가져오기
                    payload = request.post_data if request.post_data else "(GET method)"
                    
                    api_info = {
                        "url": url,
                        "method": request.method,
                        "payload": payload,
                        "keys": list(data.keys())[:5] if isinstance(data, dict) else ["List[]"],
                        "size": len(data_str)
                    }
                    
                    analysis_report["api_sources"].append(api_info)

                    # [Bingo Logic] 우리가 찾는 데이터(키워드)가 이 API 안에 있는가?
                    # URL Decoding을 통해 한글 검색어도 매칭 시도
                    decoded_keyword = urllib.parse.unquote(TARGET_KEYWORD)
                    if TARGET_KEYWORD in data_str or decoded_keyword in data_str:
                        print(f"[BINGO] 핵심 데이터 발견! ({request.method})")
                        print(f"  └ API: {url.split('?')[0][-40:]}")
                        analysis_report["key_data_sources"].append(api_info)

            except Exception: pass

        page.on("response", handle_response)
        
        # ---------------------------------------------------------
        # 페이지 제어
        # ---------------------------------------------------------
        print("🔄 페이지 새로고침 및 트래픽 수집...")
        page.reload(wait_until="domcontentloaded")
        time.sleep(2)
        
        analysis_report["tech_stack"] = analyze_tech_stack(page)
        auto_scroll(page) # 스크롤하여 Lazy Load 데이터 수집
        
        # ---------------------------------------------------------
        # 전략 수립 (Strategy Guide)
        # ---------------------------------------------------------
        stack = analysis_report["tech_stack"]
        apis = analysis_report["key_data_sources"]
        
        strategy = []
        strategy.append(f"1. Tech Stack: {', '.join(stack)}")
        
        if apis:
            strategy.append("2. [추천] API 직접 호출 (Best Performance)")
            strategy.append("   - 브라우저 없이 'requests' 라이브러리만으로 데이터 수집 가능")
            strategy.append("   - 아래 'Key APIs' 섹션의 Payload를 그대로 복사해서 POST 요청을 보내세요.")
        elif "Next.js" in stack:
            strategy.append("2. [대안] Next.js Hydration Data 추출")
            strategy.append("   - HTML 소스 내 <script id='__NEXT_DATA__'> 태그 안의 JSON 파싱 권장")
        else:
            strategy.append("2. [대안] Playwright 동적 크롤링")
            strategy.append("   - API가 숨겨져 있습니다. 현재 방식(CDP/Selenium)을 유지해야 합니다.")

        # ---------------------------------------------------------
        # 최종 리포트 출력
        # ---------------------------------------------------------
        print("\n" + "="*70)
        print(f"META-CRAWLER ANALYSIS REPORT")
        print("="*70)
        
        print("[1] 접근 전략 (Execution Strategy)")
        for line in strategy:
            print(f"  {line}")
            
        print("-" * 70)
        print(f"[2] 발견된 핵심 데이터 API (Total: {len(analysis_report['key_data_sources'])})")
        
        # 알짜배기 API 정보 출력 (최대 3개)
        for i, api in enumerate(analysis_report["key_data_sources"][:3]):
            print(f"\n  #{i+1} Endpoint: {api['url'][:80]}...")
            print(f"     METHOD : {api['method']}")
            print(f"     SCHEMA : {api['keys']}")
            # Payload가 길면 잘라서 보여줌
            payload_preview = api['payload'][:150] + "..." if len(api['payload']) > 150 else api['payload']
            print(f"     PAYLOAD: {payload_preview}")
            
        if not analysis_report["key_data_sources"]:
            print("\n  키워드가 포함된 API를 찾지 못했습니다. HTML 파싱을 고려하세요.")
            
        print("="*70)
        
        browser.close()

if __name__ == "__main__":
    run_meta_analyzer()
