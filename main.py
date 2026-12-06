import argparse
import sys
from rkllm_server.servers.gradio_app import GradioApp


def main():
    """Main entry point."""
    global chat_db

    parser = argparse.ArgumentParser(
        description="RKLLM Gradio Server with Model Management"
    )

    # Model folder or single model path
    parser.add_argument(
        "--model_folder",
        type=str,
        default=None,
        help="Path to folder containing models (recommended)",
    )
    parser.add_argument(
        "--rkllm_model_path",
        type=str,
        default=None,
        help="Path to single RKLLM model file (deprecated, use --model_folder)",
    )
    parser.add_argument(
        "--target_platform",
        type=str,
        required=True,
        choices=["rk3588", "rk3576", "rk3562", "rv1126b"],
        help="Target platform",
    )
    parser.add_argument(
        "--model_name", type=str, default="qwen", help="Model name (default: qwen)"
    )
    parser.add_argument(
        "--port", type=int, default=7860, help="Server port (default: 7860)"
    )
    parser.add_argument(
        "--host", type=str, default="0.0.0.0", help="Server host (default: 0.0.0.0)"
    )
    parser.add_argument(
        "--debug",
        default=False,
        help="Enable debug mode (default: False)",
        action="store_true",
    )

    args = parser.parse_args()

    print("=" * 60)
    print(args.debug)
    print("🚀 RKLLM Gradio Server Starting")
    print("=" * 60)

    try:
        app = GradioApp(args)
        app.startApp()

    except KeyboardInterrupt:
        print("\n👋 Shutting down server...")
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
