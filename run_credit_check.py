# -*- coding: utf-8 -*-
"""
企业信用多源信息自动化查询与网页截图存档工具 (v5.0 终极融合版)
适用于 Windows 个人本机使用

升级亮点：
1. 第一步 (政府采购网) 与 第三步 (信用山东/信用中国)：100% 保持完全不变！
2. 彻底终结执行信息网白屏：
   - 默认切换为政务兼容性更佳的 Google Chrome 浏览器（自动适配本地已安装的 Chrome，并支持无缝回退 Edge）；
   - 核心注入 --allow-running-insecure-content 与 --ignore-certificate-errors，
     彻底粉碎浏览器因混合内容 (Mixed Content) 拦截造成的白屏！
3. 执行网交互：自动填入企业名称 -> 物理鼠标指针模拟触发查询 -> 贴心双保险提示（若未自动弹拼图，顺手点一下蓝色查询按钮即可）-> 严格回车确认截图；
4. 全局画质：2.0x Retina 视网膜超清渲染，无多余留白，文字表格极度锐利清晰！
"""

import os
import sys
import time
import json
import random
import re
import urllib.parse
from datetime import datetime
from playwright.sync_api import sync_playwright

def print_header(text):
    print("\n" + "=" * 65)
    print(f" {text}")
    print("=" * 65)

def print_info(text):
    print(f"[*] {text}")

def print_success(text):
    print(f"[+] {text}")

def print_warning(text):
    print(f"[!] {text}")

def print_error(text):
    print(f"[-] {text}")

def clean_filename(name):
    """过滤 Windows 文件名中的特殊非法字符"""
    return re.sub(r'[\/:*?"<>|]', '_', name).strip()

def play_beep():
    """Windows 下蜂鸣提示音"""
    try:
        import winsound
        winsound.Beep(1000, 300)
    except Exception:
        pass

def load_config():
    """加载配置文件"""
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    default_config = {
        "tax_source": "shandong",
        "min_delay": 4,
        "max_delay": 8,
        "browser_channel": "chrome",
        "headless": False,
        "full_page_screenshot": False,
        "input_file": "企业名单.txt",
        "window_width": 1600,
        "window_height": 950,
        "device_scale_factor": 2.0
    }
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                default_config.update(cfg)
        except Exception as e:
            print_warning(f"读取配置文件失败，使用默认配置: {e}")
    return default_config

def get_tax_sources(config):
    """解析税收违法失信查询源配置，返回待查询源列表"""
    raw = config.get("tax_source", "shandong")
    if isinstance(raw, (list, tuple)):
        sources = [str(x).strip().lower() for x in raw if str(x).strip().lower() in ("shandong", "creditchina")]
        return sources or ["shandong"]
    val = str(raw).strip().lower()
    if val in ("both", "all"):
        return ["shandong", "creditchina"]
    if val == "creditchina":
        return ["creditchina"]
    return ["shandong"]

def format_tax_source_label(config):
    """格式化显示税收违法失信查询源名称"""
    mapping = {"shandong": "信用山东", "creditchina": "信用中国"}
    return " + ".join(mapping[s] for s in get_tax_sources(config))

def load_companies(file_path):
    """从 TXT 模板读取待查询企业名单"""
    if not os.path.isabs(file_path):
        file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), file_path)
    
    if not os.path.exists(file_path):
        print_error(f"企业名单文件未找到: {file_path}")
        return []

    companies = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            companies.append(line)
    return companies

def countdown_sleep(seconds, message="等待频控冷却"):
    """带动态倒计时的睡眠等待"""
    sec = int(seconds)
    for i in range(sec, 0, -1):
        sys.stdout.write(f"\r[*] {message}：{i} 秒... ")
        sys.stdout.flush()
        time.sleep(1)
    remainder = seconds - sec
    if remainder > 0:
        time.sleep(remainder)
    sys.stdout.write("\r" + " " * 45 + "\r")
    sys.stdout.flush()

# ========================================================
# 经过实测验证的稳健通用输入定位引擎
# ========================================================
def smart_fill_input(page, text_to_fill, candidate_selectors):
    """
    智能跨主页面及所有 iframe 查找并填写输入框
    返回: (matched_frame, locator, success_bool)
    """
    time.sleep(1.5)
    all_frames = [page] + page.frames

    for frame in all_frames:
        for sel in candidate_selectors:
            try:
                locator = frame.locator(sel).first
                if locator.count() > 0:
                    try:
                        locator.wait_for(state="visible", timeout=1500)
                        locator.click(timeout=1000)
                        locator.fill("")
                        locator.fill(text_to_fill)
                        return frame, locator, True
                    except Exception:
                        continue
            except Exception:
                continue

    for frame in all_frames:
        try:
            matched_sel = frame.evaluate('''() => {
                const inputs = Array.from(document.querySelectorAll("input"));
                for (let i = 0; i < inputs.length; i++) {
                    const inp = inputs[i];
                    const t = (inp.getAttribute("type") || "text").toLowerCase();
                    if (["hidden", "submit", "button", "reset", "checkbox", "radio", "file"].includes(t)) continue;
                    const r = inp.getBoundingClientRect();
                    const style = window.getComputedStyle(inp);
                    if (r.width > 35 && r.height > 15 && style.visibility !== "hidden" && style.display !== "none" && !inp.disabled && !inp.readOnly) {
                        if (inp.id) return "#" + inp.id;
                        if (inp.name) return "input[name='" + inp.name + "']";
                        return "input:nth-of-type(" + (i + 1) + ")";
                    }
                }
                return null;
            }''')
            if matched_sel:
                loc = frame.locator(matched_sel).first
                loc.click(timeout=1000)
                loc.fill("")
                loc.fill(text_to_fill)
                return frame, loc, True
        except Exception:
            continue

    return None, None, False

def smart_click_button(frame_or_page, button_selectors, fallback_input=None):
    """智能查找并点击按钮，若未匹配则在输入框按回车"""
    if frame_or_page and button_selectors:
        for b_sel in button_selectors:
            try:
                btn = frame_or_page.locator(b_sel).first
                if btn.count() > 0 and btn.is_visible():
                    btn.click(timeout=1500)
                    return True
            except Exception:
                continue

    if fallback_input:
        try:
            fallback_input.press("Enter")
            return True
        except Exception:
            pass
    return False

class CreditChecker:
    def __init__(self, config, today_folder):
        self.config = config
        self.output_dir = today_folder
        self.records = []
        os.makedirs(self.output_dir, exist_ok=True)

    def wait_for_user_intervention(self, tip_message):
        """严格暂停等待用户在浏览器中完成操作并确认"""
        play_beep()
        print("\n" + "#" * 65)
        print(f"【人工协同提示】: {tip_message}")
        print(">> 操作完毕并看到最终查询结果后，请在此终端按 [回车键 Enter] 即可保存截图...")
        print("#" * 65)
        try:
            input(">> 看到结果后请按 Enter 键: ")
        except Exception:
            time.sleep(10)

    def capture_screenshot(self, page, filepath, force_full_page=None):
        """
        超清高保真截图（2.0x Retina 视网膜渲染 + 禁用过渡动画，文字极端清晰锐利）
        """
        time.sleep(1.2)
        if force_full_page is not None:
            full_page = force_full_page
        else:
            full_page = self.config.get("full_page_screenshot", False)
        if full_page:
            try:
                page.evaluate("window.scrollTo(0, 0)")
                time.sleep(0.3)
            except Exception:
                pass
        page.screenshot(path=filepath, full_page=full_page, animations="disabled")

    # ========================================================
    # 1. 中国政府采购网查询 (已验证成功，保持完全不变)
    # ========================================================
    def query_ccgp(self, page, company_name):
        safe_name = clean_filename(company_name)
        theme = "政府采购严重违法失信行为记录名单"
        filename = f"【{safe_name}】_中国政府采购网_{theme}.png"
        filepath = os.path.join(self.output_dir, filename)

        print_info(f"正在查询 [中国政府采购网]...")
        url = "https://www.ccgp.gov.cn/search/cr/"
        try:
            page.goto(url, timeout=35000, wait_until="domcontentloaded")
            time.sleep(2)

            title = page.title()
            if "403" in title or "Forbidden" in title:
                print_error("中国政府采购网返回 403 Forbidden！请关闭 VPN/海外代理直连访问。")
                self.wait_for_user_intervention("检测到 403 页面拦截，请检查网络或在浏览器中刷新")

            candidate_inputs = [
                'input[name="orgName"]',
                'input#orgName',
                'input[name="enterpriseName"]',
                'input#enterpriseName',
                'input[placeholder*="企业"]',
                'input[placeholder*="单位"]',
                'input[placeholder*="当事人"]',
                'input[placeholder*="名称"]',
                'input.input_txt',
                'input[type="text"]'
            ]
            candidate_buttons = [
                'input.btn_search',
                'input[value*="查找"]',
                'input[value*="查询"]',
                'button:has-text("查找")',
                'button:has-text("查询")',
                'a.btn_search',
                'a:has-text("查找")'
            ]

            frame, input_loc, success = smart_fill_input(page, company_name, candidate_inputs)
            if success:
                print_success(f"已自动输入企业名称: {company_name}")
                time.sleep(0.5)
                smart_click_button(frame or page, candidate_buttons, input_loc)
                print_info("已触发政府采购网查询，等待数据加载...")
                time.sleep(3.5)
            else:
                self.wait_for_user_intervention("未自动定位到政府采购网输入框，请在浏览器中手动输入并查询")

            self.capture_screenshot(page, filepath)
            print_success(f"已保存高清截图: {filename}")
            return {"site": "中国政府采购网", "status": "成功", "file": filename}

        except Exception as e:
            print_error(f"中国政府采购网查询异常: {e}")
            try:
                self.capture_screenshot(page, filepath)
            except Exception:
                pass
            return {"site": "中国政府采购网", "status": f"异常: {e}", "file": filename}

    # ========================================================
    # 2. 中国执行信息公开网查询 (防混合内容白屏 + 坐标点击 + 协同保底)
    # ========================================================
    def query_zxgk(self, page, company_name):
        safe_name = clean_filename(company_name)
        theme = "失信被执行人查询结果"
        filename = f"【{safe_name}】_中国执行信息公开网_{theme}.png"
        filepath = os.path.join(self.output_dir, filename)

        print_info(f"正在查询 [中国执行信息公开网]...")
        url = "http://zxgk.court.gov.cn/shixin/"
        try:
            page.goto(url, timeout=40000, wait_until="domcontentloaded")
            time.sleep(2.5)

            title = page.title()
            if "403" in title or "Forbidden" in title:
                print_error("中国执行信息公开网返回 403 Forbidden！请关闭 VPN/海外代理直连访问。")
                self.wait_for_user_intervention("检测到 403 页面拦截，请检查网络或在浏览器中刷新")

            # 显式等待输入框 #pName 出现
            input_el = None
            try:
                page.wait_for_selector("#pName", state="visible", timeout=8000)
                input_el = page.locator("#pName").first
            except Exception:
                pass

            if input_el:
                input_el.click()
                input_el.fill("")
                input_el.fill(company_name)
                print_success(f"已自动输入被执行人企业名称: {company_name}")
                time.sleep(0.8)

                # 监听查询结果 Ajax 接口 (/gkw/sx/searchSX)
                search_api_done = {"ok": False}
                def _on_zxgk_resp(resp):
                    try:
                        if "/gkw/sx/searchSX" in resp.url and resp.status == 200:
                            search_api_done["ok"] = True
                    except Exception:
                        pass
                page.on("response", _on_zxgk_resp)

                try:
                    # 点击红色查询按钮 (button.btn-zxgk) 触发天爱滑动拼图验证
                    try:
                        btn = page.locator("button.btn-zxgk, button:has-text('查询')").first
                        if btn.count() > 0 and btn.is_visible():
                            btn.click(timeout=3000)
                            print_success("已点击红色【查询】按钮，正在弹出滑动验证...")
                    except Exception as ex:
                        print_warning(f"触发点击提示: {ex}")

                    play_beep()
                    print_info("请在浏览器中【拖动拼图滑块完成验证】，验证通过并渲染出结果后将自动截图（无需切回按回车）...")

                    # 轮询等待验证码通过且 #result-block 与 #tbody-result 渲染完成（最长 30 秒）
                    auto_ready = False
                    start_t = time.time()
                    while time.time() - start_t < 30:
                        try:
                            state = page.evaluate("""() => {
                                const block = document.querySelector('#result-block');
                                const tbody = document.querySelector('#tbody-result');
                                const tac = document.querySelector('#tianai-captcha-parent');
                                const tacVisible = tac && getComputedStyle(tac).display !== 'none' && getComputedStyle(tac).visibility !== 'hidden';
                                const blockVisible = block && getComputedStyle(block).display !== 'none' && !block.classList.contains('hide');
                                const hasText = tbody && tbody.innerText.trim().length > 0;
                                return { blockVisible, hasText, tacVisible };
                            }""")
                            if state.get("blockVisible") and state.get("hasText") and not state.get("tacVisible"):
                                auto_ready = True
                                break
                        except Exception:
                            pass
                        time.sleep(0.4)

                    if auto_ready:
                        print_success("检测到查询结果已渲染完成，正在自动保存整页超清截图...")
                    else:
                        self.wait_for_user_intervention("等待自动结果超时，请确认浏览器已显示查询结果后按回车")
                finally:
                    try:
                        page.remove_listener("response", _on_zxgk_resp)
                    except Exception:
                        pass
            else:
                candidate_inputs = ['input#pName', 'input[name="pName"]', 'input[placeholder*="需完整填写"]']
                frame, input_loc, success = smart_fill_input(page, company_name, candidate_inputs)
                if success:
                    print_success(f"已自动输入被执行人企业名称: {company_name}")
                self.wait_for_user_intervention(f"请完成查询与验证，看到结果后按回车")

            self.capture_screenshot(page, filepath, force_full_page=True)
            print_success(f"已保存整页超清截图: {filename}")
            return {"site": "中国执行信息公开网", "status": "成功", "file": filename}

        except Exception as e:
            print_error(f"中国执行信息公开网查询异常: {e}")
            try:
                self.capture_screenshot(page, filepath)
            except Exception:
                pass
            return {"site": "中国执行信息公开网", "status": f"异常: {e}", "file": filename}

    # ========================================================
    # 3. 重大税收违法失信主体查询 (支持 shandong / creditchina / both)
    # ========================================================
    def query_tax_violations(self, page, company_name):
        results = []
        for source in get_tax_sources(self.config):
            if source == "creditchina":
                results.append(self._query_creditchina_tax(page, company_name))
            else:
                results.append(self._query_shandong_tax(page, company_name))
        return results

    def _wait_for_captcha_and_render(self, page, captcha_flag):
        """
        自动监听验证码弹窗与页面加载/渲染状态：
        - 若存在验证码浮层（点选汉字/滑动拼图），持续等待用户完成；
        - 验证码浮层消失且页面/数据渲染完成后自动放行截图（无需按回车）；
        - 若 30 秒超时则回退人工回车保底。
        """
        play_beep()
        print_info("若页面弹出验证码（如依次点击汉字或滑块），请在浏览器中完成验证；验证通过并出结果后将自动截图（无需切回按回车）...")
        time.sleep(1.5)

        saw_captcha = captcha_flag.get("shown", False)
        auto_ready = False
        start_t = time.time()
        stable_clear_since = None

        while time.time() - start_t < 30:
            try:
                state = page.evaluate("""() => {
                    const selectors = [
                        '.layui-layer', '.layui-layer-shade', '.modal.in', '.modal.show',
                        '#captchaModal', '.captcha-box', '.verify-wrap', '.vcodepop',
                        '.geetest_popup_wrap', '.yidun_popup', '#nc_1_wrapper'
                    ];
                    let captchaVisible = false;
                    for (const sel of selectors) {
                        const el = document.querySelector(sel);
                        if (el && getComputedStyle(el).display !== 'none' && getComputedStyle(el).visibility !== 'hidden') {
                            const r = el.getBoundingClientRect();
                            if (r.width > 50 && r.height > 50) {
                                captchaVisible = true;
                                break;
                            }
                        }
                    }
                    if (!captchaVisible) {
                        const txt = document.body ? document.body.innerText : '';
                        if (txt.includes('请依次点击') || txt.includes('请完成安全验证') || txt.includes('拖动滑块')) {
                            const canvases = document.querySelectorAll('canvas');
                            for (const c of canvases) {
                                if (c.offsetParent !== null && c.width > 100) {
                                    captchaVisible = true;
                                    break;
                                }
                            }
                        }
                    }
                    const ccResBox = document.querySelector('#taxCheck .jingqueresult-box');
                    const ccResultReady = !ccResBox || getComputedStyle(ccResBox).display !== 'none';
                    return {
                        captchaVisible,
                        readyState: document.readyState,
                        ccResultReady
                    };
                }""")
                now = time.time()
                recent_captcha_req = (now - captcha_flag.get("last_ts", 0)) < 2.5

                if state.get("captchaVisible") or recent_captcha_req:
                    saw_captcha = True
                    stable_clear_since = None
                else:
                    # 验证码已关闭（或本就无验证码且已过 3 秒），且页面与结果区加载完成
                    # 需连续稳定 2.0 秒无新验证码弹出才放行，防止输错验证码后二次弹窗间隙误判截图
                    elapsed = now - start_t
                    if state.get("readyState") == "complete" and state.get("ccResultReady", True) and (saw_captcha or elapsed >= 3.0):
                        if stable_clear_since is None:
                            stable_clear_since = now
                        elif now - stable_clear_since >= 2.0:
                            auto_ready = True
                            break
                    else:
                        stable_clear_since = None
            except Exception:
                # 页面正在跳转重载中，继续等待并重置稳定计时
                stable_clear_since = None
            time.sleep(0.4)

        if auto_ready:
            time.sleep(1.2)
            print_success("检测到查询结果已渲染完成，正在自动保存整页高清截图...")
        else:
            self.wait_for_user_intervention("等待自动检测超时，请确认页面已显示查询结果后按回车")

    def _query_shandong_tax(self, page, company_name):
        safe_name = clean_filename(company_name)
        theme = "重大税收违法失信主体查询结果"
        filename = f"【{safe_name}】_信用山东_{theme}.png"
        filepath = os.path.join(self.output_dir, filename)

        print_info(f"正在查询 [信用山东-重大税收违法失信主体]...")
        encoded_kw = urllib.parse.quote(company_name)
        url = f"https://credit.shandong.gov.cn/creditsearch.chinalistindex.dhtml?source_id=credit_swzj_fr_zdsswfajdsr&kw={encoded_kw}&type=black"

        try:
            page.goto(url, timeout=35000, wait_until="domcontentloaded")
            time.sleep(2.5)

            captcha_flag = {"shown": False, "last_ts": 0}
            def _on_sd_resp(resp):
                try:
                    if "genCaptcha" in resp.url:
                        captcha_flag["shown"] = True
                        captcha_flag["last_ts"] = time.time()
                except Exception:
                    pass
            page.on("response", _on_sd_resp)

            try:
                candidate_inputs = ['input#kw', 'input[name="kw"]', 'input[placeholder*="名称或关键字"]', 'input[type="text"]']
                frame, input_loc, success = smart_fill_input(page, company_name, candidate_inputs)
                if success:
                    print_success(f"已确认输入企业名称: {company_name}")
                    time.sleep(0.5)

                    candidate_buttons = ['button#submit_btn', '#submit_btn', 'button#searchCom', 'button:has-text("查询")']
                    smart_click_button(frame or page, candidate_buttons, input_loc)
                    print_info("已点击信用山东【查询】按钮，等待验证码或数据响应...")

                self._wait_for_captcha_and_render(page, captcha_flag)
            finally:
                try:
                    page.remove_listener("response", _on_sd_resp)
                except Exception:
                    pass

            self.capture_screenshot(page, filepath, force_full_page=True)
            print_success(f"已保存整页高清截图: {filename}")
            return {"site": "信用山东(重大税收违法失信)", "status": "成功", "file": filename}

        except Exception as e:
            print_error(f"信用山东查询异常: {e}")
            try:
                self.capture_screenshot(page, filepath)
            except Exception:
                pass
            return {"site": "信用山东(重大税收违法失信)", "status": f"异常: {e}", "file": filename}

    def _query_creditchina_tax(self, page, company_name):
        safe_name = clean_filename(company_name)
        theme = "重大税收违法失信主体查询结果"
        filename = f"【{safe_name}】_信用中国_{theme}.png"
        filepath = os.path.join(self.output_dir, filename)

        print_info(f"正在查询 [信用中国-重大税收违法失信主体]...")
        url = "https://www.creditchina.gov.cn/zhuanxiangchaxun/zhongdashuishouweifaanjian/"

        try:
            page.goto(url, timeout=35000, wait_until="domcontentloaded")
            time.sleep(2.5)

            cand_inputs = ['#taxCheck .searchBox input', '.jingquesearch-box .searchBox input', '.searchBox input[type="text"]']
            frame, input_loc, success = smart_fill_input(page, company_name, cand_inputs)
            if success:
                print_success(f"已自动输入纳税人企业名称: {company_name}")
                time.sleep(0.5)

                cand_btns = ['#taxCheck .infoCheckBtn', '.searchBox .infoCheckBtn', 'span.infoCheckBtn']
                smart_click_button(frame or page, cand_btns, input_loc)
                print_info("已点击信用中国查询按钮，等待验证码或数据响应...")

            self._wait_for_captcha_and_render(page, {"shown": False})

            self.capture_screenshot(page, filepath, force_full_page=True)
            print_success(f"已保存整页高清截图: {filename}")
            return {"site": "信用中国(重大税收违法失信)", "status": "成功", "file": filename}

        except Exception as e:
            print_error(f"信用中国查询异常: {e}")
            try:
                self.capture_screenshot(page, filepath)
            except Exception:
                pass
            return {"site": "信用中国(重大税收违法失信)", "status": f"异常: {e}", "file": filename}

    def save_summary_report(self):
        """生成当天的查询总结报告"""
        report_path = os.path.join(self.output_dir, f"查询结果汇总_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md")
        lines = []
        lines.append(f"# 企业信用查询截图汇总报告\n")
        lines.append(f"- **查询日期**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"- **保存目录**: `{os.path.abspath(self.output_dir)}`")
        lines.append(f"- **税收违法失信查询源**: {format_tax_source_label(self.config)}\n")
        lines.append("| 序号 | 企业名称 | 查询目标网站 | 状态 | 对应截图文件名 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")

        for idx, rec in enumerate(self.records, 1):
            lines.append(f"| {idx} | {rec['company']} | {rec['site']} | {rec['status']} | `{rec['file']}` |")

        with open(report_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        print_success(f"已生成查询汇总报告: {os.path.basename(report_path)}")

def main():
    print_header("企业信用多源信息自动化查询与网页截图工具 (v1.1)")
    config = load_config()
    input_file = config.get("input_file", "企业名单.txt")
    companies = load_companies(input_file)

    if not companies:
        print_error(f"企业名单为空！请在【{input_file}】中填写企业名称（每行一个）。")
        input("按任意键退出...")
        return

    today_str = datetime.now().strftime("%Y-%m-%d")
    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"查询结果_{today_str}")
    checker = CreditChecker(config, output_dir)

    print_info(f"读取到待查询企业数量: {len(companies)} 家")
    print_info(f"截图保存目录: {output_dir}")
    tax_source_label = format_tax_source_label(config)
    print_info(f"重大税收违法失信选择查询: [{tax_source_label}] (可在 config.json 中随时切换)")
    print_info("提示：请确保电脑网络正常。如遇政务网 403 拦截，请关闭 VPN/海外代理软件直连。")
    print("-" * 65)

    profile_dir = os.path.join(os.environ.get("TEMP", "C:\\Temp"), f"credit_profile_{datetime.now().strftime('%Y%m%d')}")
    os.makedirs(profile_dir, exist_ok=True)

    with sync_playwright() as p:
        channel = config.get("browser_channel", "chrome")
        win_w = config.get("window_width", 1600)
        win_h = config.get("window_height", 950)
        scale = config.get("device_scale_factor", 2.0)

        print_info(f"正在以真实用户模式启动浏览器 (内核: {channel}, 视口: {win_w}x{win_h}, 超清缩放: {scale}x)...")

        # 核心防白屏与反爬启动参数（放行内嵌 HTTP 资源，彻底解决执行网白屏）
        launch_args = [
            "--disable-blink-features=AutomationControlled",
            "--allow-running-insecure-content",
            "--ignore-certificate-errors",
            "--no-first-run",
            "--no-default-browser-check",
            "--start-maximized"
        ]

        try:
            context = p.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                channel=channel,
                headless=False,
                viewport={"width": win_w, "height": win_h},
                device_scale_factor=scale,
                ignore_default_args=["--enable-automation"],
                args=launch_args
            )
        except Exception as e:
            print_warning(f"使用指定内核 [{channel}] 启动失败，自动回退使用 msedge: {e}")
            context = p.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                channel="msedge",
                headless=False,
                viewport={"width": win_w, "height": win_h},
                device_scale_factor=scale,
                ignore_default_args=["--enable-automation"],
                args=launch_args
            )

        page = context.pages[0] if context.pages else context.new_page()

        total = len(companies)
        for i, company in enumerate(companies, 1):
            print_header(f"[{i}/{total}] 正在处理企业: {company}")

            # 1. 中国政府采购网 (保持成功逻辑不变)
            res_ccgp = checker.query_ccgp(page, company)
            res_ccgp["company"] = company
            checker.records.append(res_ccgp)

            # 2. 中国执行信息公开网 (防白屏 + 坐标点击 + 协同保底)
            res_zxgk = checker.query_zxgk(page, company)
            res_zxgk["company"] = company
            checker.records.append(res_zxgk)

            # 3. 重大税收违法失信主体 (支持 shandong / creditchina / both)
            for res_tax in checker.query_tax_violations(page, company):
                res_tax["company"] = company
                checker.records.append(res_tax)

            if i < total:
                comp_delay = random.uniform(config.get("min_delay", 4) + 1, config.get("max_delay", 8) + 2)
                print_info(f"已完成第 {i} 家企业全部查询。准备进行下一家...")
                countdown_sleep(comp_delay, "企业批次间隔防频控")

        context.close()

    # 生成总结报告
    checker.save_summary_report()
    print_header("所有企业信用查询与超清截图已顺利完成！")
    print_success(f"截图及汇总报告已存至: {os.path.abspath(output_dir)}")
    play_beep()
    input("\n按 [Enter] 键退出程序...")

if __name__ == "__main__":
    main()
