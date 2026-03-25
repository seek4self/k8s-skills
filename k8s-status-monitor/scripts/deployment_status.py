#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kubernetes Deployment 状态查看脚本
显示 Deployment 的详细状态、副本分布、滚动更新进度等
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


def get_deployment_info(name: str, namespace: str) -> Optional[dict]:
    """获取 Deployment 详细信息"""
    code, stdout, stderr = run_kubectl([
        "get", "deployment", name, "-n", namespace, "-o", "json"
    ])

    if code != 0:
        print(f"错误: 无法获取 Deployment 信息: {stderr}")
        return None

    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        print("错误: 无法解析 kubectl 输出")
        return None


def get_deployment_pods(name: str, namespace: str) -> List[dict]:
    """获取 Deployment 关联的 Pod"""
    code, stdout, stderr = run_kubectl([
        "get", "pods", "-n", namespace,
        "-l", f"app={name}",
        "-o", "json"
    ])

    if code != 0:
        return []

    try:
        data = json.loads(stdout)
        return data.get("items", [])
    except json.JSONDecodeError:
        return []


def get_all_deployments(namespace: str) -> List[str]:
    """获取命名空间中所有 Deployment"""
    code, stdout, stderr = run_kubectl([
        "get", "deployments", "-n", namespace, "-o", "name"
    ])

    if code != 0:
        return []

    deployments = []
    for line in stdout.strip().split("\n"):
        if line.startswith("deployment.apps/"):
            deployments.append(line[16:])
    return deployments


def get_replicaset_info(deployment_name: str, namespace: str) -> List[dict]:
    """获取 Deployment 的 ReplicaSet 信息"""
    code, stdout, stderr = run_kubectl([
        "get", "replicasets", "-n", namespace,
        "-l", f"app={deployment_name}",
        "-o", "json"
    ])

    if code != 0:
        return []

    try:
        data = json.loads(stdout)
        return data.get("items", [])
    except json.JSONDecodeError:
        return []


def display_deployment_status(deploy_info: dict, pods: List[dict], replicasets: List[dict]):
    """显示 Deployment 状态"""
    metadata = deploy_info.get("metadata", {})
    spec = deploy_info.get("spec", {})
    status = deploy_info.get("status", {})

    name = metadata.get("name", "未知")
    namespace = metadata.get("namespace", "未知")

    print("=" * 60)
    print("=== Deployment 状态报告 ===")
    print("=" * 60)
    print(f"名称: {name}")
    print(f"命名空间: {namespace}")

    # 副本状态
    replicas = status.get("replicas", 0)
    ready_replicas = status.get("readyReplicas", 0)
    available_replicas = status.get("availableReplicas", 0)
    updated_replicas = status.get("updatedReplicas", 0)
    desired_replicas = spec.get("replicas", 0)

    print(f"\n--- 副本状态 ---")
    print(f"期望副本数: {desired_replicas}")
    print(f"当前副本数: {replicas}")
    print(f"就绪副本数: {ready_replicas}")
    print(f"可用副本数: {available_replicas}")
    print(f"已更新副本数: {updated_replicas}")

    # 健康状态
    health_percentage = (ready_replicas / desired_replicas * 100) if desired_replicas > 0 else 100
    health_icon = "✓" if health_percentage == 100 else "⚠️" if health_percentage >= 50 else "✗"
    print(f"健康度: {health_icon} {health_percentage:.1f}%")

    # 策略
    strategy = spec.get("strategy", {})
    strategy_type = strategy.get("type", "Unknown")
    print(f"\n--- 更新策略 ---")
    print(f"策略类型: {strategy_type}")

    if strategy_type == "RollingUpdate":
        rolling = strategy.get("rollingUpdate", {})
        max_surge = rolling.get("maxSurge", "25%")
        max_unavailable = rolling.get("maxUnavailable", "25%")
        print(f"最大激增: {max_surge}")
        print(f"最大不可用: {max_unavailable}")

    # 条件
    print(f"\n--- 条件 ---")
    conditions = status.get("conditions", [])
    for condition in conditions:
        cond_type = condition.get("type", "")
        cond_status = condition.get("status", "")
        reason = condition.get("reason", "")
        message = condition.get("message", "")

        status_icon = "✓" if cond_status == "True" else "✗"
        print(f"  {status_icon} {cond_type}")
        if reason:
            print(f"     原因: {reason}")
        if message:
            print(f"     信息: {message}")

    # 资源配置
    template_spec = spec.get("template", {}).get("spec", {})
    containers = template_spec.get("containers", [])

    print(f"\n--- 容器资源配置 ---")
    for container in containers:
        cname = container.get("name", "未知")
        image = container.get("image", "未知")
        resources = container.get("resources", {})
        requests = resources.get("requests", {})
        limits = resources.get("limits", {})

        print(f"  {cname}:")
        print(f"    镜像: {image}")

        cpu_req = requests.get("cpu", "未设置")
        cpu_lim = limits.get("cpu", "未设置")
        mem_req = requests.get("memory", "未设置")
        mem_lim = limits.get("memory", "未设置")

        print(f"    CPU: {cpu_req} / {cpu_lim} (请求/限制)")
        print(f"    内存: {mem_req} / {mem_lim} (请求/限制)")

    # Pod 分布
    if pods:
        print(f"\n--- Pod 分布 ({len(pods)} 个 Pod) ---")
        node_distribution = {}
        for pod in pods:
            pod_spec = pod.get("spec", {})
            node_name = pod_spec.get("nodeName", "未知")
            node_distribution[node_name] = node_distribution.get(node_name, 0) + 1

        for node, count in sorted(node_distribution.items()):
            print(f"  {node}: {count} 个 Pod")

        # Pod 状态摘要
        print(f"\n--- Pod 状态摘要 ---")
        for pod in pods[:5]:  # 只显示前 5 个
            pod_name = pod.get("metadata", {}).get("name", "未知")
            pod_status = pod.get("status", {}).get("phase", "未知")
            pod_ip = pod.get("status", {}).get("podIP", "无")
            print(f"  {pod_name}: {pod_status} (IP: {pod_ip})")

        if len(pods) > 5:
            print(f"  ... 还有 {len(pods) - 5} 个 Pod")

    # ReplicaSet 信息
    if replicasets:
        print(f"\n--- ReplicaSet 历史 ---")
        for rs in sorted(replicasets, key=lambda x: x.get("metadata", {}).get("creationTimestamp", ""), reverse=True)[:3]:
            rs_name = rs.get("metadata", {}).get("name", "未知")
            rs_status = rs.get("status", {})
            rs_replicas = rs_status.get("replicas", 0)
            rs_ready = rs_status.get("readyReplicas", 0)
            print(f"  {rs_name}: {rs_ready}/{rs_replicas} 就绪")

    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="查看 Kubernetes Deployment 状态",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "deployment",
        help="Deployment 名称或使用 --all 查看所有"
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
        "auth", "can-i", "get", "deployments", "-n", args.namespace
    ])
    if code != 0:
        print(f"错误: 没有权限获取 Deployment 信息: {stderr}")
        sys.exit(2)

    # 确定要查看的 Deployment 列表
    if args.deployment == "--all":
        deployment_names = get_all_deployments(args.namespace)
        if not deployment_names:
            print(f"命名空间 {args.namespace} 中没有找到 Deployment")
            sys.exit(1)
    else:
        deployment_names = [args.deployment]

    # 显示每个 Deployment 的状态
    for deploy_name in deployment_names:
        deploy_info = get_deployment_info(deploy_name, args.namespace)
        if not deploy_info:
            print(f"无法获取 Deployment {deploy_name} 的信息")
            continue

        pods = get_deployment_pods(deploy_name, args.namespace)
        replicasets = get_replicaset_info(deploy_name, args.namespace)

        display_deployment_status(deploy_info, pods, replicasets)

    print(f"\n完成。检查了 {len(deployment_names)} 个 Deployment。")


if __name__ == "__main__":
    main()
