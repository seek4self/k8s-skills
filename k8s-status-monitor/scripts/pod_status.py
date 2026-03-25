#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kubernetes Pod 状态查看脚本
显示 Pod 的详细状态、资源使用、容器状态、事件等信息
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime
from typing import Optional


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


def get_pod_info(pod_name: str, namespace: str) -> Optional[dict]:
    """获取 Pod 详细信息"""
    code, stdout, stderr = run_kubectl([
        "get", "pod", pod_name, "-n", namespace, "-o", "json"
    ])

    if code != 0:
        print(f"错误: 无法获取 Pod 信息: {stderr}")
        return None

    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        print("错误: 无法解析 kubectl 输出")
        return None


def get_pod_metrics(pod_name: str, namespace: str) -> Optional[dict]:
    """获取 Pod 资源使用指标"""
    code, stdout, stderr = run_kubectl([
        "top", "pod", pod_name, "-n", namespace, "--containers"
    ])

    if code != 0:
        return None

    # 解析输出
    metrics = {}
    lines = stdout.strip().split("\n")
    if len(lines) > 1:
        # 跳过表头
        for line in lines[1:]:
            parts = line.split()
            if len(parts) >= 4:
                container_name = parts[1]
                metrics[container_name] = {
                    "cpu": parts[2],
                    "memory": parts[3]
                }
    return metrics if metrics else None


def get_pod_events(pod_name: str, namespace: str) -> list:
    """获取 Pod 相关事件"""
    code, stdout, stderr = run_kubectl([
        "get", "events", "-n", namespace,
        "--field-selector", f"involvedObject.name={pod_name}",
        "--sort-by=.lastTimestamp"
    ])

    if code != 0:
        return []

    events = []
    lines = stdout.strip().split("\n")
    if len(lines) > 1:
        # 解析事件输出
        for line in lines[1:]:
            parts = line.split()
            if len(parts) >= 6:
                events.append({
                    "type": parts[1],
                    "reason": parts[2],
                    "age": parts[3],
                    "message": " ".join(parts[5:])
                })
    return events[-10:]  # 只返回最近 10 条


def get_all_pods(namespace: str) -> list:
    """获取命名空间中所有 Pod"""
    code, stdout, stderr = run_kubectl([
        "get", "pods", "-n", namespace, "-o", "name"
    ])

    if code != 0:
        print(f"错误: 无法获取 Pod 列表: {stderr}")
        return []

    pods = []
    for line in stdout.strip().split("\n"):
        if line.startswith("pod/"):
            pods.append(line[4:])
    return pods


def format_duration(start_time: str) -> str:
    """格式化持续时间"""
    try:
        # 解析 Kubernetes 时间格式
        start = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
        now = datetime.now(start.tzinfo)
        delta = now - start

        if delta.days > 0:
            return f"{delta.days}d"
        hours = delta.seconds // 3600
        if hours > 0:
            return f"{hours}h"
        minutes = (delta.seconds % 3600) // 60
        return f"{minutes}m"
    except:
        return "未知"


def display_pod_status(pod_info: dict, metrics: Optional[dict], events: list):
    """显示 Pod 状态"""
    metadata = pod_info.get("metadata", {})
    spec = pod_info.get("spec", {})
    status = pod_info.get("status", {})

    name = metadata.get("name", "未知")
    namespace = metadata.get("namespace", "未知")
    node_name = spec.get("nodeName", "未知")
    pod_ip = status.get("podIP", "未知")
    phase = status.get("phase", "未知")
    start_time = status.get("startTime", "")

    print("=" * 60)
    print("=== Pod 状态报告 ===")
    print("=" * 60)
    print(f"名称: {name}")
    print(f"命名空间: {namespace}")
    print(f"节点: {node_name}")
    print(f"Pod IP: {pod_ip}")
    print(f"状态: {phase}")
    if start_time:
        print(f"运行时长: {format_duration(start_time)}")

    # 条件
    print("\n--- 条件 ---")
    conditions = status.get("conditions", [])
    for condition in conditions:
        cond_type = condition.get("type", "")
        cond_status = condition.get("status", "")
        status_icon = "✓" if cond_status == "True" else "✗"
        print(f"  {status_icon} {cond_type}")

    # 容器状态
    print("\n--- 容器状态 ---")
    container_statuses = status.get("containerStatuses", [])
    for cs in container_statuses:
        cname = cs.get("name", "未知")
        cstate = cs.get("state", {})
        restart_count = cs.get("restartCount", 0)

        # 确定状态
        if "running" in cstate:
            state_str = f"Running ({format_duration(cstate['running'].get('startedAt', ''))})"
        elif "waiting" in cstate:
            state_str = f"Waiting: {cstate['waiting'].get('reason', 'Unknown')}"
        elif "terminated" in cstate:
            state_str = f"Terminated: {cstate['terminated'].get('reason', 'Unknown')}"
        else:
            state_str = "Unknown"

        print(f"  名称: {cname}")
        print(f"  状态: {state_str}")
        print(f"  重启次数: {restart_count}")

        # 显示资源使用
        if metrics and cname in metrics:
            m = metrics[cname]
            print(f"  CPU: {m.get('cpu', 'N/A')}")
            print(f"  内存: {m.get('memory', 'N/A')}")
        print()

    # 初始化容器状态
    init_container_statuses = status.get("initContainerStatuses", [])
    if init_container_statuses:
        print("--- 初始化容器 ---")
        for cs in init_container_statuses:
            cname = cs.get("name", "未知")
            cstate = cs.get("state", {})
            if "running" in cstate:
                state_str = "Running"
            elif "terminated" in cstate:
                state_str = f"Completed ({cstate['terminated'].get('exitCode', '?')})"
            else:
                state_str = "Waiting"
            print(f"  {cname}: {state_str}")
        print()

    # 资源限制（从 spec 获取）
    print("--- 资源配置 ---")
    containers = spec.get("containers", [])
    for container in containers:
        cname = container.get("name", "未知")
        resources = container.get("resources", {})
        requests = resources.get("requests", {})
        limits = resources.get("limits", {})

        cpu_req = requests.get("cpu", "未设置")
        cpu_lim = limits.get("cpu", "未设置")
        mem_req = requests.get("memory", "未设置")
        mem_lim = limits.get("memory", "未设置")

        print(f"  {cname}:")
        print(f"    CPU 请求/限制: {cpu_req} / {cpu_lim}")
        print(f"    内存 请求/限制: {mem_req} / {mem_lim}")
    print()

    # 事件
    if events:
        print("--- 最近事件 ---")
        for event in events[-5:]:  # 只显示最近 5 条
            event_type = event.get("type", "")
            reason = event.get("reason", "")
            age = event.get("age", "")
            message = event.get("message", "")

            icon = "⚠️" if event_type == "Warning" else "ℹ️"
            print(f"  {icon} [{reason}] {age} - {message[:60]}...")
    else:
        print("--- 最近事件: 无 ---")

    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="查看 Kubernetes Pod 状态",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "pod",
        help="Pod 名称或使用 --all 查看所有 Pod"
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
    parser.add_argument(
        "--metrics",
        action="store_true",
        help="尝试获取资源使用指标"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        dest="all_pods",
        help="查看命名空间中所有 Pod"
    )

    args = parser.parse_args()

    # 检查 kubectl 访问权限
    code, _, stderr = run_kubectl([
        "auth", "can-i", "get", "pods", "-n", args.namespace
    ])
    if code != 0:
        print(f"错误: 没有权限获取 Pod 信息: {stderr}")
        sys.exit(2)

    # 确定要查看的 Pod 列表
    if args.pod == "--all" or args.all_pods:
        pod_names = get_all_pods(args.namespace)
        if not pod_names:
            print(f"命名空间 {args.namespace} 中没有找到 Pod")
            sys.exit(1)
    else:
        pod_names = [args.pod]

    # 收集所有输出
    full_output = []

    for pod_name in pod_names:
        # 获取 Pod 信息
        pod_info = get_pod_info(pod_name, args.namespace)
        if not pod_info:
            print(f"无法获取 Pod {pod_name} 的信息")
            continue

        # 获取指标（如果请求）
        metrics = None
        if args.metrics:
            metrics = get_pod_metrics(pod_name, args.namespace)

        # 获取事件
        events = get_pod_events(pod_name, args.namespace)

        # 显示状态
        display_pod_status(pod_info, metrics, events)

    print(f"\n完成。检查了 {len(pod_names)} 个 Pod。")


if __name__ == "__main__":
    main()
