"""Parse commands and dispatch to the selected workbench feature."""

import argparse
from pathlib import Path

import yaml

from ap_workbench.paths import builtin_presets_dir


def _team_arguments(parser):
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--preset", type=Path, help="整队 YAML 路径")
    inputs.add_argument("--example", metavar="NAME", help="内置整队样板名称")
    parser.add_argument("--registry-dir", type=Path, help="注册表目录")


def _parser():
    parser = argparse.ArgumentParser(description="《蓝色星原：旅谣》面板与战斗计算")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build-registry", help="从数值 TSV、中文 CSV 和规则编译注册表")
    build.add_argument("--tables-dir", type=Path, help="数值 TSV 目录（APW_TABLES_DIR）")
    build.add_argument("--text-dir", type=Path, help="中文 CSV 目录（APW_TEXT_DIR）")
    build.add_argument("--rules-dir", "--sources-dir", dest="sources_dir", type=Path, help="YAML 规则目录")
    build.add_argument("--out-dir", type=Path, help="输出注册表目录")
    build.add_argument("--data-version", help="游戏数据版本（默认使用编译器版本）")

    panel = commands.add_parser("panel", help="计算整队养成面板")
    _team_arguments(panel)
    panel.add_argument("--format", choices=("table", "json"), default="table")
    panel.add_argument("--compare-factors", action="store_true")

    rotation = commands.add_parser("rotation", help="预处理或结算木桩排轴")
    _team_arguments(rotation)
    rotation.add_argument("--script", required=True)
    rotation.add_argument("--initial-slot", type=int, choices=(1, 2, 3), default=1, help="脚本未指定 @N 时的初始槽位")
    rotation.add_argument("--format", choices=("text", "json"), default="text")
    rotation.add_argument("--insert-f", type=int, action="append", default=[], metavar="STEP",
                          help="在指定原始步位后插入合击 f（可重复指定）")
    rotation.add_argument("--auto-skills", choices=("AUTO_CD", "OFF"), default="AUTO_CD")
    rotation.add_argument("--timing", choices=("timed", "step"), default="timed")
    rotation.add_argument("--no-kibo-dmg", action="store_true", help="总伤不计奇波自身伤害")
    rotation_mode = rotation.add_mutually_exclusive_group()
    rotation_mode.add_argument("--pass1-only", action="store_true", help="预处理并查看合击插点")
    rotation_mode.add_argument("--compare-factors", action="store_true", help="对照启用与停用奇波因子的结算")

    serve = commands.add_parser("serve", help="启动网页配装工作台")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000, help="起始端口（0 自动分配，端口被占用时顺延）")
    serve.add_argument("--registry-dir", type=Path, help="注册表目录")
    serve.add_argument("--presets-dir", type=Path, help="可写的用户预设库根目录")
    serve.add_argument("--web-dist-dir", type=Path, help="前端构建目录")
    serve.add_argument("--open", action="store_true", help="服务就绪后打开默认浏览器")
    return parser


def _load_team(args):
    from ap_workbench.domain.team import TeamBuildConfig

    path = args.preset
    if path is None:
        choices = {file.stem.casefold(): file for file in (builtin_presets_dir() / "teams").glob("*.yaml")}
        path = choices.get(args.example.casefold())
        if path is None:
            choices_text = "、".join(sorted(choices))
            raise ValueError(f"未知内置整队样板 {args.example!r}。可用样板：{choices_text}")
    return TeamBuildConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8-sig")))


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "build-registry":
            from ap_workbench.registry.compiler.build import build_registry, print_build

            options = {key: value for key, value in vars(args).items() if key != "command" and value is not None}
            print_build(build_registry(**options))
        elif args.command == "serve":
            from .serve import run_serve

            run_serve(args)
        else:
            from ap_workbench.registry.loader import load_registry

            from .panel import run_panel
            from .rotation import run_rotation

            config = _load_team(args)
            registry = load_registry(args.registry_dir)
            run = run_panel if args.command == "panel" else run_rotation
            run(args, config, registry)
    except (OSError, ValueError, KeyError, yaml.YAMLError) as exc:
        parser.exit(2, f"错误 {exc}\n")
    return 0
