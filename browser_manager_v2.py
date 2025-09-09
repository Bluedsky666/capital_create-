import random
import string

import requests
import time
from functools import wraps
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import WebDriverException
from typing import Optional, Dict, Any


# 重试装饰器
def retry_operation(max_retries: int = 4, retry_delay: int = 5):
    """通用重试装饰器"""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries:
                        raise RuntimeError(f"操作超过最大重试次数 ({max_retries})") from e
                    # print(f"⚠️ 第 {attempt} 次调用失败，重试中...: {e}")
                    time.sleep(retry_delay)
            return None

        return wrapper

    return decorator


class BrowserDriverManager:
    """独立返回 Selenium WebDriver 的类"""

    def __init__(self, api_base: str = "http://localhost:50325"):
        self.profile_id: Optional[str] = None
        self.api_base = api_base
        self.driver: Optional[webdriver.Chrome] = None

    @retry_operation(max_retries=5, retry_delay=5)
    def _get_proxy(self) -> Dict[str, str]:
        """获取美国HTTP代理（带重试机制）"""
        proxy_api = "https://info.proxy.abcproxy.com/extractProxyIp"
        params = {
            "regions": "jp",
            # "regions": self.ip_country_code,
            "num": 1,
            "protocol": "https",
            "return_type": "json",
            "lh": 1,
            "mode": 1
        }

        response = requests.get(proxy_api, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        # print(data)
        #
        # if data.get("code") != 0 or not data.get("success"):
        #     raise ValueError(f"代理API错误: {data.get('msg', '未知错误')}")
        #
        # proxy_info = data["data"][0]
        # return {
        #     "proxy_soft": "other",
        #     "proxy_type": "http",
        #     "proxy_host": proxy_info["ip"],
        #     "proxy_port": str(proxy_info["port"])
        # }
        # 检查响应状态
        if data.get("code") == 0 and data.get("success"):
            # 如果成功，返回代理信息
            proxy_info = data["data"][0]
            return {
                "proxy_soft": "other",
                "proxy_type": "http",
                "proxy_host": proxy_info["ip"],
                "proxy_port": str(proxy_info["port"]),
            }
        elif data.get("code") != 0 and not data.get("success"):
            # 如果区域不可用，将国家代码改为 'us' 并重新尝试
            # print("⚠️ 检测到区域不可用，切换到 US 区域重试...")
            params["regions"] = "US"
        else:
            # 如果是其他错误，抛出异常
            raise ValueError(f"代理API错误: {data.get('msg', '未知错误')}")

    def get_proxy(self):
        """获取美国HTTP代理（带重试机制）"""
        # 生成随机小写字母和数字的十位数
        random_part = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))

        return {
            "proxy_soft": "other",
            "proxy_type": "http",
            "proxy_host": 'na.28d9ba1e1f73a955.abcproxy.vip',
            "proxy_port": '4950',
            "proxy_user": f'abc8335384_vh43-zone-star-region-US-session-{random_part}-sessTime-30',
            "proxy_password": 'Aa112211',
        }

    @retry_operation(max_retries=5, retry_delay=5)
    def _create_profile(self) -> str:
        """创建浏览器配置（带重试机制）"""
        # proxy_config = self._get_proxy()
        proxy_config = self.get_proxy()

        payload = {
            "name": "ccc_apply",
            "group_id": "0",
            "user_proxy_config": proxy_config,
            "tabs": ["https://capitaloneshopping.com"],
            "fingerprint_config": {
                "automatic_timezone": "1",
                "language": ["en-US", "en"],
                "webrtc": "disabled",
                # "screen_resolution": "800_600",
                "random_ua": {"ua_browser": ["chrome"], "ua_version": ["138"], "ua_system_version": ["Windows 10"]},
                # "random_ua": {"ua_browser": ["chrome"], "ua_version": ["138"], "ua_system_version": ["Mac OS X 15"]},
                # "browser_kernel_config": {"version": "ua_auto", "type": "chrome"},
                "browser_kernel_config": {"version": "138", "type": "chrome"},
                # 新增的部分
                'webgl': '3',
                # 'webgl_config': {"unmasked_vendor": "Apple Inc.", "unmasked_renderer": "Apple GPU",
                #                  "webgpu": {"webgpu_switch": "1"}}
            },
            "launch_args": [
                "--blink-settings=imagesEnabled=false",
                # "--window-size=800,600",
                "--disable-notifications"
            ]
        }

        response = requests.post(
            f"{self.api_base}/api/v2/browser-profile/create",
            json=payload,
            timeout=30
        )
        response_data = response.json()
        # print(response_data)
        if response_data.get("code") != 0:
            raise RuntimeError(f"创建失败: {response_data.get('msg', '未知错误')}")
        return response_data["data"]["profile_id"]

    @retry_operation(max_retries=5, retry_delay=5)
    def _start_browser(self) -> Dict[str, Any]:
        """启动浏览器实例（带重试机制）"""
        payload = {
            "profile_id": self.profile_id,
            "proxy_detection": "0",
            "delete_cache": "1",
        }
        response = requests.post(
            f"{self.api_base}/api/v2/browser-profile/start",
            json=payload,
            timeout=30
        )
        response_data = response.json()
        if response_data.get("code") != 0:
            raise RuntimeError(f"启动失败: {response_data.get('msg', '未知错误')}")
        return response_data["data"]

    @retry_operation(max_retries=5, retry_delay=5)
    def _init_driver(self, debug_address: str, driver_path: str):
        """初始化 Selenium WebDriver（带重试机制）"""
        try:
            options = webdriver.ChromeOptions()
            options.add_experimental_option("debuggerAddress", debug_address)

            service = Service(executable_path=driver_path)
            self.driver = webdriver.Chrome(service=service, options=options)
            self.driver.implicitly_wait(10)
        except WebDriverException as e:
            raise RuntimeError(f"驱动初始化失败: {str(e)}")

    def get_driver(self) -> Optional[webdriver.Chrome]:
        """返回浏览器 WebDriver 实例"""
        try:
            # 创建配置
            self.profile_id = self._create_profile()
            time.sleep(2)
            # print(f'{self.profile_id} 已创建成功')
            # 启动浏览器
            browser_info = self._start_browser()
            # print(f'浏览器 {self.profile_id} 启动信息: {browser_info}')
            # 初始化 WebDriver
            self._init_driver(
                debug_address=browser_info["ws"]["selenium"],
                driver_path=browser_info["webdriver"]
            )
            return self.driver

        except Exception as e:
            print(f"⚠️ 获取 WebDriver 异常: {e}")
            return None

    def cleanup(self):
        """清理资源：关闭浏览器和删除配置"""
        if self.driver:
            try:
                self.driver.quit()
                # print("✅ WebDriver 已成功关闭")
            except Exception as e:
                # print(f"⚠️ WebDriver 关闭异常: {e}")
                pass
            time.sleep(3)
        if self.profile_id:
            # 检查浏览器是否打开
            response0 = requests.get(
                f"{self.api_base}/api/v2/browser-profile/active",
                params={"profile_id": self.profile_id},
                timeout=20
            )
            response_data0 = response0.json()
            status = response_data0["data"]["status"]
            # print(f'浏览器{self.profile_id} 的状态为 {status}')
            if status == "Active":
                # 关闭浏览器实例
                while True:
                    try:
                        response = requests.post(
                            f"{self.api_base}/api/v2/browser-profile/stop",
                            json={"profile_id": self.profile_id},
                            timeout=20
                        )
                        response_data = response.json()
                        # print(f'{self.profile_id} 关闭响应: {response_data}')
                        if response_data.get("code") != 0:
                            raise RuntimeError(f"关闭浏览器失败: {response_data.get('msg', '未知错误')}")
                        # print("✅ 浏览器实例已成功关闭")
                        break  # 成功关闭后退出循环
                    except Exception as e:
                        # print(f"⚠️ 关闭浏览器失败: {e}")
                        time.sleep(3)  # 每次失败后等待 2 秒重试
            else:
                print(f'浏览器状态为{status}')
            time.sleep(3)
            # 删除浏览器配置
            while True:
                try:
                    response = requests.post(
                        f"{self.api_base}/api/v2/browser-profile/delete",
                        json={"profile_id": [self.profile_id]},
                        timeout=20
                    )
                    response_data = response.json()
                    if response_data.get("code") != 0:
                        raise RuntimeError(f"删除配置失败: {response_data.get('msg', '未知错误')}")
                    # print("✅ 浏览器配置已成功删除")
                    break  # 成功删除后退出循环
                except Exception as e:
                    # print(f"⚠️ 删除配置失败: {e}")
                    time.sleep(3)  # 每次失败后等待 2 秒重试


Browser = BrowserDriverManager()
driver = Browser.get_driver()
print(driver)
