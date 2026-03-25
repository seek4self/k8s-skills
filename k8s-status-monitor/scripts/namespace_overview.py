#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kubernetes 命名空间概览脚本
显示命名空间的整体资源使用情况、Pod 分布、服务列表等
"""

import argparse
import json
import subprocess
import sys
from collections import defaultdict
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


def get_namespace_info(namespace: str) -> Optional[dict]:
    """获取命名空间信息"""
    code, stdout, stderr = run_kubectl([
        "get", "namespace", namespace, "-o", "json"
    ])

    if code != 0:
        return None

    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        return None


def get_all_pods(namespace: str) -> list:
    """获取命名空间中所有 Pod"""
    code, stdout, stderr = run_kubectl([
        "get", "pods", "-n", namespace, "-o", "json"
    ])

    if code != 0:
        return []

    try:
        data = json.loads(stdout)
        return data.get("items", [])
    except json.JSONDecodeError:
        return []


def get_all_services(namespace: str) -> list:
    """获取命名空间中所有 Service"""
    code, stdout, stderr = run_kubectl([
        "get", "services", "-n", namespace, "-o", "json"
    ])

    if code != 0:
        return []

    try:
        data = json.loads(stdout)
        return data.get("items", [])
    except json.JSONDecodeError:
        return []


def get_all_deployments(namespace: str) -> list:
    """获取命名空间中所有 Deployment"""
    code, stdout, stderr = run_kubectl([
        "get", "deployments", "-n", namespace, "-o", "json"
    ])

    if code != 0:
        return []

    try:
        data = json.loads(stdout)
        return data.get("items", [])
    except json.JSONDecodeError:
        return []


def get_pod_metrics(namespace: str) -> dict:
    """获取 Pod 资源使用指标"""
    code, stdout, stderr = run_kubectl([
        "top", "pods", "-n", namespace
    ])

    if code != 0:
        return {}

    metrics = {}
    lines = stdout.strip().split("\n")
    if len(lines) > 1:
        for line in lines[1:]:
            parts = line.split()
            if len(parts) >= 3:
                pod_name = parts[0]
                metrics[pod_name] = {
                    "cpu": parts[1],
                    "memory": parts[2] if len(parts) > 2 else "N/A"
                }
    return metrics


def get_resource_quotas(namespace: str) -> list:
    """获取资源配额"""
    code, stdout, stderr = run_kubectl([
        "get", "resourcequota", "-n", namespace, "-o", "json"
    ])

    if code != 0:
        return []

    try:
        data = json.loads(stdout)
        return data.get("items", [])
    except json.JSONDecodeError:
        return []


def get_limit_ranges(namespace: str) -> list:
    """获取限制范围"""
    code, stdout, stderr = run_kubectl([
        "get", "limitrange", "-n", namespace, "-o", "json"
    ])

    if code != 0:
        return []

    try:
        data = json.loads(stdout)
        return data.get("items", [])
    except json.JSONDecodeError:
        return []


def display_namespace_overview(
    namespace: str,
    ns_info: Optional[dict],
    pods: list,
    services: list,
    deployments: list,
    metrics: dict,
    quotas: list,
    limit_ranges: list
):
    """显示命名空间概览"""
    print("=" * 70)
    print(f"=== 命名空间概览: {namespace} ===")
    print("=" * 70)

    # 命名空间基本信息
    if ns_info:
        status = ns_info.get("status", {}).get("phase", "未知")
        labels = ns_info.get("metadata", {}).get("labels", {})
        created = ns_info.get("metadata", {}).get("creationTimestamp", "")

        print(f"\n--- 基本信息 ---")
        print(f"状态: {status}")
        print(f"创建时间: {created}")
        if labels:
            print(f"标签: {len(labels)} 个")
            for k, v in list(labels.items())[:5]:
                print(f"  {k}: {v}")
            if len(labels) > 5:
                print(f"  ... 还有 {len(labels) - 5} 个标签")

    # 资源统计
    print(f"\n--- 资源统计 ---")
    print(f"Pods: {len(pods)}")
    print(f"Services: {len(services)}")
    print(f"Deployments: {len(deployments)}")

    # Pod 状态统计
    if pods:
        print(f"\n--- Pod 状态分布 ---")
        status_counts = defaultdict(int)
        ready_counts = {"ready": 0, "not_ready": 0}

        for pod in pods:
            phase = pod.get("status", {}).get("phase", "Unknown")
            status_counts[phase] += 1

            # 检查就绪状态
            conditions = pod.get("status", {}).get("conditions", [])
            is_ready = False
            for cond in conditions:
                if cond.get("type") == "Ready" and cond.get("status") == "True":
                    is_ready = True
                    break

            if is_ready:
                ready_counts["ready"] += 1
            else:
                ready_counts["not_ready"] += 1

        for status, count in sorted(status_counts.items()):
            icon = "✓" if status == "Running" else "⚠️" if status == "Pending" else "✗"
            print(f"  {icon} {status}: {count}")

        print(f"\n就绪状态: {ready_counts['ready']}/{len(pods)} ({ready_counts['ready']/len(pods)*100:.1f}%)")

    # 节点分布
    if pods:
        print(f"\n--- Pod 节点分布 ---")
        node_distribution = defaultdict(int)
        for pod in pods:
            node = pod.get("spec", {}).get("nodeName", "未知")
            node_distribution[node] += 1

        for node, count in sorted(node_distribution.items()):
            print(f"  {node}: {count} 个 Pod")

    # 资源使用（如果可用）
    if metrics:
        print(f"\n--- 资源使用 (Top 10 CPU) ---")
        sorted_pods = sorted(
            metrics.items(),
            key=lambda x: x[1].get("cpu", "0m"),
            reverse=True
        )[:10]

        for pod_name, pod_metrics in sorted_pods:
            cpu = pod_metrics.get("cpu", "N/A")
            memory = pod_metrics.get("memory", "N/A")
            print(f"  {pod_name}: CPU {cpu}, 内存 {memory}")

    # Deployment 状态
    if deployments:
        print(f"\n--- Deployment 状态 ({len(deployments)} 个) ---")

        total_desired = 0
        total_ready = 0

        for deploy in deployments[:5]:  # 只显示前 5 个
            name = deploy.get("metadata", {}).get("name", "未知")
            status = deploy.get("status", {})
            spec = deploy.get("spec", {})

            desired = spec.get("replicas", 0)
            ready = status.get("readyReplicas", 0)

            total_desired += desired
            total_ready += ready

            health = f"{ready}/{desired}"
            icon = "✓" if ready == desired else "⚠️" if ready > 0 else "✗"
            print(f"  {icon} {name}: {health} 就绪")

        if len(deployments) > 5:
            print(f"  ... 还有 {len(deployments) - 5} 个 Deployment")

        print(f"\n总计: {total_ready}/{total_desired} 副本就绪")

    # Service 列表
    if services:
        print(f"\n--- Service 列表 ({len(services)} 个) ---")

        for svc in services[:5]:  # 只显示前 5 个
            name = svc.get("metadata", {}).get("name", "未知")
            svc_type = svc.get("spec", {}).get("type", "ClusterIP")
            cluster_ip = svc.get("spec", {}).get("clusterIP", "无")

            ports = svc.get("spec", {}).get("ports", [])
            port_info = ", ".join([str(p.get("port", "")) for p in ports[:2]])
            if len(ports) > 2:
                port_info += f" (+{len(ports)-2})"

            print(f"  {name}: {svc_type} ({cluster_ip}) 端口: {port_info}")

        if len(services) > 5:
            print(f"  ... 还有 {len(services) - 5} 个 Service")

    # 资源配额
    if quotas:
        print(f"\n--- 资源配额 ({len(quotas)} 个) ---")
        for quota in quotas:
            name = quota.get("metadata", {}).get("name", "未知")
            status = quota.get("status", {})
            used = status.get("used", {})
            hard = status.get("hard", {})

            print(f"  {name}:")
            for resource, limit in list(hard.items())[:3]:
                used_val = used.get(resource, "0")
                print(f"    {resource}: {used_val} / {limit}")

    # 限制范围
    if limit_ranges:
        print(f"\n--- 限制范围 ({len(limit_ranges)} 个) ---")
        for lr in limit_ranges:
            name = lr.get("metadata", {}).get("name", "未知")
            print(f"  {name}")

    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="查看 Kubernetes 命名空间概览",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "namespace",
        nargs="?",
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

    args = parser.parse_args()

    # 检查权限
    code, _, stderr = run_kubectl([
        "auth", "can-i", "get", "pods", "-n", args.namespace
    ])
    if code != 0:
        print(f"错误: 没有权限访问命名空间 {args.namespace}: {stderr}")
        sys.exit(2)

    print(f"正在收集命名空间 {args.namespace} 的信息...")

    # 收集信息
    ns_info = get_namespace_info(args.namespace)
    pods = get_all_pods(args.namespace)
    services = get_all_services(args.namespace)
    deployments = get_all_deployments(args.namespace)
    quotas = get_resource_quotas(args.namespace)
    limit_ranges = get_limit_ranges(args.namespace)

    metrics = {}
    if args.metrics:
        metrics = get_pod_metrics(args.namespace)

    # 显示概览
    display_namespace_overview(
        args.namespace,
        ns_info,
        pods,
        services,
        deployments,
        metrics,
        quotas,
        limit_ranges
    )

    print(f"\n概览完成。命名空间 {args.namespace} 包含:")
    print(f"  - Pods: {len(pods)}")
    print(f"  - Services: {len(services)}")
    print(f"  - Deployments: {len(deployments)}")


if __name__ == "__main__":
    main()
