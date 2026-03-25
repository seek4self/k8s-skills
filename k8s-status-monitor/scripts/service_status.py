#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kubernetes Service 状态查看脚本
显示 Service 的端点、后端 Pod 状态、流量分布等
"""

import argparse
import json
import subprocess
import sys
from typing import Optional, List


def run_kubectl(args: list, capture_output: bool = True) -> tuple:
    """执行 kubectl 命令"""
    cmd = ["kubectl"] + args
    try:
        result = subprocess.run(
            cmd,
            capture_output=capture_output,
            text=True,
            check=False
        )
        return result.returncode, result.stdout, result.stderr
    except FileNotFoundError:
        print("错误: 未找到 kubectl 命令。请确保 kubectl 已安装并添加到 PATH。")
        sys.exit(2)


def get_service_info(name: str, namespace: str) -> Optional[dict]:
    """获取 Service 详细信息"""
    code, stdout, stderr = run_kubectl([
        "get", "service", name, "-n", namespace, "-o", "json"
    ])

    if code != 0:
        print(f"错误: 无法获取 Service 信息: {stderr}")
        return None

    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        print("错误: 无法解析 kubectl 输出")
        return None


def get_endpoints(name: str, namespace: str) -> Optional[dict]:
    """获取 Service 的 Endpoints"""
    code, stdout, stderr = run_kubectl([
        "get", "endpoints", name, "-n", namespace, "-o", "json"
    ])

    if code != 0:
        return None

    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        return None


def get_service_pods(name: str, namespace: str) -> List[dict]:
    """获取 Service 关联的 Pod"""
    # 先获取 Service 的 selector
    svc_info = get_service_info(name, namespace)
    if not svc_info:
        return []

    selector = svc_info.get("spec", {}).get("selector", {})
    if not selector:
        return []

    # 构建 label selector
    label_selectors = [f"{k}={v}" for k, v in selector.items()]
    selector_str = ",".join(label_selectors)

    code, stdout, stderr = run_kubectl([
        "get", "pods", "-n", namespace,
        "-l", selector_str,
        "-o", "json"
    ])

    if code != 0:
        return []

    try:
        data = json.loads(stdout)
        return data.get("items", [])
    except json.JSONDecodeError:
        return []


def get_all_services(namespace: str) -> List[str]:
    """获取命名空间中所有 Service"""
    code, stdout, stderr = run_kubectl([
        "get", "services", "-n", namespace, "-o", "name"
    ])

    if code != 0:
        return []

    services = []
    for line in stdout.strip().split("\n"):
        if line.startswith("service/"):
            services.append(line[8:])
    return services


def display_service_status(svc_info: dict, endpoints: Optional[dict], pods: List[dict]):
    """显示 Service 状态"""
    metadata = svc_info.get("metadata", {})
    spec = svc_info.get("spec", {})

    name = metadata.get("name", "未知")
    namespace = metadata.get("namespace", "未知")

    print("=" * 60)
    print("=== Service 状态报告 ===")
    print("=" * 60)
    print(f"名称: {name}")
    print(f"命名空间: {namespace}")

    # 基本信息
    svc_type = spec.get("type", "ClusterIP")
    cluster_ip = spec.get("clusterIP", "无")
    external_ips = spec.get("externalIPs", [])

    print(f"\n--- 基本信息 ---")
    print(f"类型: {svc_type}")
    print(f"Cluster IP: {cluster_ip}")

    if external_ips:
        print(f"外部 IP: {', '.join(external_ips)}")

    if svc_type == "LoadBalancer":
        lb_status = spec.get("status", {}).get("loadBalancer", {})
        lb_ingress = lb_status.get("ingress", [])
        if lb_ingress:
            print(f"LoadBalancer 入口:")
            for ingress in lb_ingress:
                ip = ingress.get("ip", "")
                hostname = ingress.get("hostname", "")
                if ip:
                    print(f"  IP: {ip}")
                if hostname:
                    print(f"  主机名: {hostname}")

    # 端口信息
    ports = spec.get("ports", [])
    print(f"\n--- 端口配置 ({len(ports)} 个端口) ---")
    for port in ports:
        port_name = port.get("name", "未命名")
        port_num = port.get("port", "")
        target_port = port.get("targetPort", "")
        protocol = port.get("protocol", "TCP")
        node_port = port.get("nodePort", "")

        port_info = f"  {port_name}: {port_num} → {target_port}/{protocol}"
        if node_port:
            port_info += f" (NodePort: {node_port})"
        print(port_info)

    # Selector
    selector = spec.get("selector", {})
    if selector:
        print(f"\n--- 标签选择器 ---")
        for k, v in selector.items():
            print(f"  {k}: {v}")

    # Endpoints
    print(f"\n--- 端点状态 ---")
    if endpoints:
        subsets = endpoints.get("subsets", [])
        if subsets:
            total_endpoints = 0
            ready_endpoints = 0

            for subset in subsets:
                addresses = subset.get("addresses", [])
                not_ready = subset.get("notReadyAddresses", [])
                total_endpoints += len(addresses) + len(not_ready)
                ready_endpoints += len(addresses)

            print(f"就绪端点: {ready_endpoints}")
            print(f"未就绪端点: {total_endpoints - ready_endpoints}")
            print(f"总端点: {total_endpoints}")

            # 显示端点详情
            if ready_endpoints > 0:
                print(f"\n端点列表:")
                for subset in subsets:
                    addresses = subset.get("addresses", [])
                    for addr in addresses[:10]:  # 最多显示 10 个
                        ip = addr.get("ip", "未知")
                        target_ref = addr.get("targetRef", {})
                        pod_name = target_ref.get("name", "未知")
                        print(f"  ✓ {ip} ({pod_name})")

                    if len(addresses) > 10:
                        print(f"  ... 还有 {len(addresses) - 10} 个端点")
        else:
            print("  ⚠️ 没有可用的端点")
    else:
        print("  ⚠️ 无法获取端点信息")

    # 关联 Pod
    if pods:
        print(f"\n--- 后端 Pod ({len(pods)} 个) ---")

        ready_count = 0
        for pod in pods:
            pod_status = pod.get("status", {})
            conditions = pod_status.get("conditions", [])
            for cond in conditions:
                if cond.get("type") == "Ready" and cond.get("status") == "True":
                    ready_count += 1
                    break

        print(f"就绪 Pod: {ready_count}/{len(pods)}")

        for pod in pods[:5]:  # 只显示前 5 个
            pod_name = pod.get("metadata", {}).get("name", "未知")
            pod_status = pod.get("status", {}).get("phase", "未知")
            pod_ip = pod.get("status", {}).get("podIP", "无")

            # 检查就绪状态
            is_ready = False
            conditions = pod.get("status", {}).get("conditions", [])
            for cond in conditions:
                if cond.get("type") == "Ready":
                    is_ready = cond.get("status") == "True"
                    break

            status_icon = "✓" if is_ready else "✗"
            print(f"  {status_icon} {pod_name}: {pod_status} (IP: {pod_ip})")

        if len(pods) > 5:
            print(f"  ... 还有 {len(pods) - 5} 个 Pod")
    else:
        print(f"\n--- 后端 Pod ---")
        print("  ⚠️ 没有找到匹配选择器的 Pod")

    # Session Affinity
    session_affinity = spec.get("sessionAffinity", "None")
    if session_affinity != "None":
        print(f"\n--- 会话亲和性 ---")
        print(f"类型: {session_affinity}")

    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="查看 Kubernetes Service 状态",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "service",
        help="Service 名称或使用 --all 查看所有"
    )
    parser.add_argument(
        "-n", "--namespace",
        default="default",
        help="命名空间 (默认: default)"
    )
    parser.add_argument(
        "-o", "--output",
        help="输出到文件"
    )

    args = parser.parse_args()

    # 检查权限
    code, _, stderr = run_kubectl([
        "auth", "can-i", "get", "services", "-n", args.namespace
    ])
    if code != 0:
        print(f"错误: 没有权限获取 Service 信息: {stderr}")
        sys.exit(2)

    # 确定要查看的 Service 列表
    if args.service == "--all":
        service_names = get_all_services(args.namespace)
        if not service_names:
            print(f"命名空间 {args.namespace} 中没有找到 Service")
            sys.exit(1)
    else:
        service_names = [args.service]

    # 显示每个 Service 的状态
    for svc_name in service_names:
        svc_info = get_service_info(svc_name, args.namespace)
        if not svc_info:
            print(f"无法获取 Service {svc_name} 的信息")
            continue

        endpoints = get_endpoints(svc_name, args.namespace)
        pods = get_service_pods(svc_name, args.namespace)

        display_service_status(svc_info, endpoints, pods)

    print(f"\n完成。检查了 {len(service_names)} 个 Service。")


if __name__ == "__main__":
    main()
