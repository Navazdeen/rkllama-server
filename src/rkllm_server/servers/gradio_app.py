"""
Enhanced Gradio interface for RKLLM model inference.

This server exposes the RKLLM model through a Gradio web interface.
It uses the same underlying inference engine as the Flask server.

Features:
- Web-based chat interface with rich history display
- Real-time streaming responses
- Multi-session support (independent chat sessions)
- Conversation context management
- Automatic history summarization when too long
- Enhanced UI elements with better organization
- Model configuration options
"""

from argparse import Namespace
import sys

import gradio as gr
from rkllm_server.inference import (
    ModelManager,
)

from rkllm_server.db.chat_database import sessionManager
from rkllm_server.utils.utils import Config


class GradioApp:
    """Gradio application for RKLLM"""

    def __init__(self, args: Namespace):
        self.args = args
        self.config = self.buildConfig()
        self.app = self.buildInterface()

    def initializeApp(self):
        """Initialize the Gradio app components"""
        demo = self.buildInterface()
        demo.launch(
            server_name=self.args.host,
            server_port=self.args.port,
            share=False,
            show_error=True,
        )

    def buildConfig(self) -> type[Config]:
        """Build configuration for the Gradio app"""
        Config.model_name = self.args.model_name
        Config.target_platform = self.args.target_platform
        print("=" * 60)
        print("🚀 RKLLM Gradio Server Starting")
        print("=" * 60)

        # Initialize chat database
        print("💾 Initializing chat database...")
        Config.chat_db = sessionManager.initChatDatabase()
        print("✅ Chat database initialized")
        # Initialize model manager if folder provided
        if self.args.model_folder:
            print(f"📁 Using model folder: {self.args.model_folder}")
            # if not ModelManager.initializeModelManager(
            #     model_folder=self.args.model_folder,
            #     platform=self.args.target_platform,
            #     config=Config,
            # ):
            #     print("❌ Failed to initialize model manager")
            #     sys.exit(1)
        elif self.args.rkllm_model_path:
            print(
                f"⚠️  Using deprecated single model path. Consider using --model_folder"
            )
            # if not ModelManager.initializeModel(
            #     self.args.rkllm_model_path,
            #     self.args.target_platform,
            #     self.args.model_name,
            # ):
            #     print("❌ Failed to initialize model")
            #     sys.exit(1)
        else:
            print("❌ Either --model_folder or --rkllm_model_path must be provided")
        print(f"📱 Creating Gradio interface...")
        return Config

    def buildInterface(self):
        """Build ChatGPT-like interface"""
        with gr.Blocks() as gradio_app:
            # State
            messages_state = gr.State(value=[])

            # Top header (model name + status)
            with gr.Row(elem_classes="top-header"):
                with gr.Column(scale=1):
                    gr.Markdown(f"**{Config.model_name}**", elem_classes="top-title")
                with gr.Column(scale=0, min_width=120):
                    status_html = gr.HTML(value=self._get_status_indicator("available"), elem_classes="status-indicator-html")

            # Main wrapper with sidebars and centered chat
            with gr.Row(elem_classes="main-wrapper"):
                # Left collapsible sidebar
                with gr.Column(scale=0, min_width=260, elem_classes="left-sidebar") as left_col:
                    with gr.Column(elem_classes="sidebar-inner"):
                        left_new = gr.Button("＋ New chat", elem_classes="left-new-btn")
                        left_search = gr.Textbox(placeholder="Search chats", show_label=False, elem_classes="left-search")
                        gr.Markdown("**Recent**", elem_classes="left-label")
                        left_history = gr.Radio(choices=["Chat 1", "Chat 2", "Chat 3"], label=None, elem_classes="left-history")

                # Center column - narrow, centered panel like ChatGPT
                with gr.Column(scale=1, elem_classes="center-column"):
                    with gr.Row(elem_classes="center-panel"):
                        # actual centered panel
                        with gr.Column(scale=1, min_width=600, elem_classes="panel"):
                            messages_display = gr.HTML(value=self._render_messages([]), elem_classes="center-messages")
                            with gr.Row(elem_classes="composer-row"):
                                msg = gr.Textbox(placeholder=f"Message {Config.model_name}", show_label=False, lines=1, max_lines=8, elem_classes="composer-input")
                                submit = gr.Button("➤", elem_classes="composer-send")

                # Right collapsible sidebar (empty for now)
                with gr.Column(scale=0, min_width=260, elem_classes="right-sidebar") as right_col:
                    with gr.Column(elem_classes="sidebar-inner"):
                        gr.Markdown("**Info**", elem_classes="right-label")
                        gr.Markdown("_Coming soon_", elem_classes="right-note")

            # Sidebar toggle handlers
            left_new.click(fn=self._create_new_chat, outputs=[messages_display, msg, messages_state])

            submit.click(fn=self._process_message, inputs=[msg, messages_state], outputs=[messages_display, msg, messages_state])
            msg.submit(fn=self._process_message, inputs=[msg, messages_state], outputs=[messages_display, msg, messages_state])

        return gradio_app

    def _get_custom_css(self) -> str:
        """ChatGPT-like CSS and layout tweaks"""
        return """
        :root{
            --bg:#ffffff;
            --muted:#f7f7f8;
            --text:#0d0d0d;
            --sub:#6b7280;
            --accent:#7c3aed;
            --border:#e6e6ea;
        }

        html,body,.gradio-container{height:100%;margin:0;padding:0;background:var(--bg);font-family:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,'Helvetica Neue',Arial}

        .top-header{padding:12px 24px;border-bottom:1px solid var(--border);display:flex;align-items:center}
        .top-title{font-weight:600;color:var(--text);font-size:16px}
        .status-indicator-html{display:flex;align-items:center;justify-content:flex-end}

        .main-wrapper{display:flex;height:calc(100% - 52px)}

        .left-sidebar{width:260px;border-right:1px solid var(--border);background:var(--bg);padding:12px;overflow:auto}
        .left-sidebar .left-new-btn{width:100%;border-radius:8px;padding:10px 12px;background:transparent;border:1px solid var(--border)}
        .left-search{margin-top:10px;border-radius:8px;padding:8px 10px;background:var(--muted);border:1px solid var(--border)}
        .left-label{margin-top:12px;color:var(--sub);font-size:12px}

        .center-column{flex:1;display:flex;justify-content:center;overflow:auto}
        .center-panel{display:flex;justify-content:center;width:100%}
        .panel{max-width:820px;width:100%;display:flex;flex-direction:column;height:100%;}

        .center-messages{flex:1;overflow:auto;padding:28px 20px;background:transparent}

        /* message bubbles */
        .message-wrapper{display:flex;margin:12px 0}
        .message-wrapper.bot{justify-content:flex-start}
        .message-wrapper.user{justify-content:flex-end}

        .message-bubble{max-width:72%;padding:14px;border-radius:14px;line-height:1.5}
        .message-bubble.bot{background:var(--muted);color:var(--text);border:1px solid var(--border)}
        .message-bubble.user{background:var(--text);color:#fff}

        /* actions on hover */
        .message-actions{display:flex;gap:8px;opacity:0;transition:opacity .12s}
        .message-bubble:hover .message-actions{opacity:1}
        .action-btn{background:transparent;border:1px solid rgba(0,0,0,0.06);padding:6px;border-radius:6px;font-size:12px;cursor:pointer}

        /* composer */
        .composer-row{display:flex;gap:12px;padding:14px;border-top:1px solid var(--border);align-items:flex-end}
        .composer-input textarea{min-height:40px;max-height:160px;border-radius:12px;padding:12px;border:1px solid var(--border);background:var(--muted)}
        .composer-send{background:var(--accent);color:#fff;border-radius:999px;width:44px;height:44px;border:none;font-size:16px}

        .right-sidebar{width:260px;border-left:1px solid var(--border);padding:12px;background:var(--bg)}

        @media (max-width:900px){.left-sidebar,.right-sidebar{display:none}.panel{max-width:100%}.composer-row{padding:10px}}
        """

    def _process_message(self, user_msg: str, history: list):
        """Process user message and return response"""
        if not user_msg.strip():
            return self._render_messages(history), "", history

        # Normalize history format to list of [user, bot]
        if history is None:
            history = []

        # Append user message and simulated bot response
        bot_response = f"This is a response to: {user_msg}\n\nReplace this with actual model inference."
        history.append([user_msg, bot_response])

        # Return rendered HTML, cleared input, and updated history
        return self._render_messages(history), "", history

    def _render_messages(self, messages_history: list) -> str:
        """Render messages as HTML"""
        md = MarkdownIt()
        html_content = '<div class="chat-messages">'

        # Support two formats:
        # 1) list of pairs: [(user_text, bot_text), ...]
        # 2) list of tuples like ("User", message) from older handlers
        for item in messages_history:
            # pairs format where item is [user_text, bot_text]
            if isinstance(item, (list, tuple)) and len(item) == 2 and not (item[0] in ("User", "Bot") and isinstance(item[1], str)):
                user_text, bot_text = item
                user_html = md.render(user_text)
                bot_html = md.render(bot_text)
                html_content += f"""
                <div class="message-wrapper user">
                    <div class="message-bubble user">{user_html}
                        <div class="message-actions">
                            <button class="action-btn edit-btn" data-role="edit">Edit</button>
                            <button class="action-btn copy-btn" data-role="copy">Copy</button>
                            <button class="action-btn undo-btn" data-role="undo">Undo</button>
                        </div>
                    </div>
                </div>
                """
                html_content += f"""
                <div class="message-wrapper bot">
                    <div class="message-bubble bot">{bot_html}
                        <div class="message-actions">
                            <button class="action-btn copy-btn" data-role="copy">Copy</button>
                            <button class="action-btn regen-btn" data-role="regenerate">Regenerate</button>
                        </div>
                    </div>
                </div>
                """
            elif isinstance(item, (list, tuple)) and len(item) == 2 and item[0] in ("User", "Bot"):
                role, message = item
                rendered = md.render(message)
                if role == "User":
                    html_content += f"""
                    <div class="message-wrapper user">
                        <div class="message-bubble user">{rendered}
                            <div class="message-actions">
                                <button class="action-btn edit-btn" data-role="edit">Edit</button>
                                <button class="action-btn copy-btn" data-role="copy">Copy</button>
                                <button class="action-btn undo-btn" data-role="undo">Undo</button>
                            </div>
                        </div>
                    </div>
                    """
                else:
                    html_content += f"""
                    <div class="message-wrapper bot">
                        <div class="message-bubble bot">{rendered}
                            <div class="message-actions">
                                <button class="action-btn copy-btn" data-role="copy">Copy</button>
                                <button class="action-btn regen-btn" data-role="regenerate">Regenerate</button>
                            </div>
                        </div>
                    </div>
                    """

        # Attach small script to wire up client-side actions (copy/edit/undo/regenerate)
        html_content += """
        </div>
        <script>
        (function(){
            function findInput(){
                return document.querySelector('.composer-input textarea, .composer-input input, .composer-input');
            }

            document.querySelectorAll('.action-btn.copy-btn').forEach(btn=>{
                btn.addEventListener('click', (e)=>{
                    const text = e.target.closest('.message-bubble').innerText.replace(/EditCopyUndoRegenerate/g, '').trim();
                    navigator.clipboard.writeText(text);
                });
            });

            document.querySelectorAll('.action-btn.edit-btn').forEach(btn=>{
                btn.addEventListener('click', (e)=>{
                    const text = e.target.closest('.message-bubble').innerText.replace(/EditCopyUndoRegenerate/g, '').trim();
                    const input = findInput();
                    if(input){
                        if(input.tagName === 'TEXTAREA' || input.tagName === 'INPUT') input.value = text;
                        else input.querySelector('textarea')?.value = text;
                        input.focus();
                    }
                });
            });

            document.querySelectorAll('.action-btn.undo-btn').forEach(btn=>{
                btn.addEventListener('click', (e)=>{
                    const wrapper = e.target.closest('.message-wrapper');
                    if(wrapper) wrapper.remove();
                });
            });

            document.querySelectorAll('.action-btn.regen-btn').forEach(btn=>{
                btn.addEventListener('click', (e)=>{
                    const botWrapper = e.target.closest('.message-wrapper');
                    if(!botWrapper) return;
                    // try to find previous user message text
                    let prev = botWrapper.previousElementSibling;
                    while(prev && !prev.classList.contains('user')) prev = prev.previousElementSibling;
                    const userText = prev?.querySelector('.message-bubble')?.innerText || '';
                    const input = findInput();
                    if(input){
                        if(input.tagName === 'TEXTAREA' || input.tagName === 'INPUT') input.value = userText;
                        else input.querySelector('textarea')?.value = userText;
                        // click the send button if present
                        const send = document.querySelector('.composer-send button, .composer-send');
                        if(send) send.click();
                    }
                });
            });
        })();
        </script>
        """

        return html_content

    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters"""
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
        )

    def _create_new_chat(self):
        """Create a new chat session"""
        # Initialize new chat in database
        new_chat_id = sessionManager.createNewSession()
        empty_html = self._render_messages([])

        return (
            new_chat_id,  # current_chat_id
            empty_html,  # messages_display
            "",  # message_input
            [],  # messages_history
            ["Chat 1", "Chat 2", "Chat 3"],  # historical_chats
        )

    def _handle_message_with_display(self, message: str, messages_history: list):
        """Handle message and return HTML display"""
        if not message.strip():
            return (
                self._render_messages(messages_history),
                "",
                messages_history,
            )

        # Add user message
        messages_history.append(("User", message))

        # Simulate bot response (replace with actual inference)
        bot_response = f"I received your message: '{message}'\n\nThis is a simulated response from {Config.model_name}. Replace this with actual model inference."
        messages_history.append(("Bot", bot_response))

        return (
            self._render_messages(messages_history),
            "",
            messages_history,
        )

    def _handle_message(self, message: str, messages_history: list):
        """Legacy handler - kept for compatibility"""
        return self._handle_message_with_display(message, messages_history)

    def _get_status_indicator(self, status: str) -> str:
        """Get HTML for status indicator"""
        if status == "busy":
            return '<div class="status-indicator status-busy"></div>'
        return '<div class="status-indicator status-available"></div>'

    def _get_header_text(self, status: str) -> str:
        """Get header text with status"""
        status_text = "Busy 🔄" if status == "busy" else "Available ✓"
        return f"# {Config.model_name.upper()}\n**Status:** {status_text}"

    def startApp(self):
        """Start the Gradio app"""
        print(f"🌐 Launching server on {self.args.host}:{self.args.port}")
        print("📖 Access interface at: http://localhost:7860")
        print("=" * 60)

        try:
            self.app.launch(
                server_name=self.args.host,
                server_port=self.args.port,
                share=False,
                show_error=True,
                debug=self.args.debug,
                css=self._get_custom_css(),
            )
        except KeyboardInterrupt:
            print("\n👋 Shutting down server...")
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            sys.exit(1)


if __name__ == "__main__":
    demo = GradioApp(
        Namespace(
            model_folder="~/models",
            model_name="Qwen",
            target_platform="rk3588",
            host="",
            port=7860,
            debug=True,
        )
    ).app
    demo.launch()
