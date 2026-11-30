"""실행 중인 서버를 Windows Chrome에서 확인합니다."""
import argparse

from playwright.sync_api import expect, sync_playwright


def run(base_url: str):
    with sync_playwright() as playwright, playwright.chromium.launch(channel="chrome") as browser:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base_url)
        form = page.get_by_role("region", name="주거 조건 입력")
        submit = form.get_by_role("button", name="예상 월세 확인하기")
        expect(submit).to_be_enabled()
        expect(page.get_by_text("주거 조건을 입력하고 예측을 실행하면", exact=False)).to_be_visible()
        expect(page.locator(".bar-row")).to_have_count(9)

        area = form.get_by_label("전용면적", exact=True)
        area.fill("")
        submit.click()
        expect(page.get_by_text("전용면적 값을 입력해 주세요.")).to_be_visible()
        expect(area).to_be_focused()
        area.fill("22")
        form.locator("label").filter(has_text="투룸").click()
        form.get_by_label("집 방향").select_option("남서향")
        form.locator("label").filter(has_text="있음").click()

        with page.expect_response(lambda response: response.url.endswith("/api/predict")) as event:
            submit.click()
        assert event.value.ok
        expected = event.value.json()["predicted_monthly_cost"]
        expect(page.locator(".amount strong")).to_have_text(f"{expected:.1f}")
        expect(page.get_by_text("월세비용 + 관리비 포함", exact=True)).to_be_visible()
        expect(page.locator(".summary")).to_contain_text("투룸")
        expect(page.locator(".summary")).to_contain_text("남서향")
        expect(page.get_by_role("img", name="보증금별 예상 월 주거비 선그래프")).to_be_visible()

        slider = page.get_by_role("slider", name="보증금 선택")
        output = page.locator("output")
        previous = output.inner_text()
        point = page.locator(".selection-point")
        previous_x = point.get_attribute("cx")
        slider.press("ArrowRight")
        assert output.inner_text() != previous
        assert point.get_attribute("cx") != previous_x

        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        assert page.locator(".result").bounding_box()["y"] > form.bounding_box()["y"]
        expect(slider).to_be_visible()
        page.route("**/api/predict", lambda route: route.fulfill(
            status=503, json={"detail": "예측 서버에 문제가 발생했습니다."},
        ))
        submit.click()
        expect(page.get_by_role("alert")).to_have_text("예측 서버에 문제가 발생했습니다.")
        assert not errors, errors
        print(f"Chrome 통과: 예측 {expected:.1f}만 원, 슬라이더, 중요도, 모바일, 빈값과 서버 오류")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    run(parser.parse_args().url)
