// gravitchat 웹 UI — /api/chat SSE 스트림을 소비하는 채팅 클라이언트.
// 서버는 무상태: answer 이벤트로 받은 history를 저장했다가 다음 요청에 그대로 보낸다.
//
// 이 UI에는 Gravit 관리자 토큰을 발급받을 수단이 없다 — 서버를
// GRAVITCHAT_DEV_NO_AUTH=true 로 띄운 로컬 개발용이다. 실서비스에서는
// gravit-admin-web(Ravvit 화면)이 Authorization: Bearer 헤더를 붙여 호출한다.

// web을 API와 다른 도메인에 배포할 때: index.html의 <script>에서
// window.GRAVITCHAT_API_BASE = "https://api.example.com" 지정. 미지정 시 동일 출처.
const API_BASE = window.GRAVITCHAT_API_BASE || "";

const chat = document.getElementById("chat");
const form = document.getElementById("form");
const input = document.getElementById("input");
const send = document.getElementById("send");

let history = []; // 서버가 준 불투명 값 — 수정 금지, 초기화는 []

// 서버 상태 확인 — 모델·활성 도구를 헤더에 표시한다. auth가 off가 아니면 인증이 필요하다는 뜻.
async function refreshHealth() {
  try {
    const h = await (await fetch(`${API_BASE}/api/health`)).json();
    const tools = (h.tools || []).join("+") || "도구 없음";
    const auth = h.auth === "off" ? "" : " · 인증 필요 (관리자 페이지에서 이용)";
    document.getElementById("meta").textContent = `${h.model} · ${tools}${auth}`;
  } catch {
    /* 서버 미기동 등 — 채팅 시도 시 오류로 표면화됨 */
  }
}
refreshHealth();

document.getElementById("reset").onclick = () => {
  history = [];
  chat.innerHTML = "";
  input.focus();
};

// 자주 쓰는 질문: 클릭 → 입력창에 채움. {자리표시자}가 있으면 선택해 바로 교체 입력 가능
document.querySelectorAll(".prompt").forEach((btn) => {
  btn.onclick = () => {
    const text = btn.textContent;
    input.value = text;
    input.focus();
    const placeholder = text.match(/\{[^}]+\}/);
    if (placeholder) input.setSelectionRange(placeholder.index, placeholder.index + placeholder[0].length);
  };
});

function el(tag, cls, parent) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (parent) parent.appendChild(node);
  return node;
}

function addMessage(role, who) {
  const msg = el("div", `msg ${role}`, chat);
  el("div", "who", msg).textContent = who;
  return msg;
}

function renderMarkdown(target, text) {
  target.innerHTML = DOMPurify.sanitize(marked.parse(text));
  target.querySelectorAll("a").forEach((a) => { a.target = "_blank"; a.rel = "noopener"; });
}

function scrollDown() {
  window.scrollTo({ top: document.body.scrollHeight });
}

// SSE 스트림을 읽어 이벤트별 콜백을 호출한다
async function readSSE(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let sep;
    while ((sep = buffer.indexOf("\n\n")) !== -1) {
      const chunk = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      let event = "message", data = "";
      for (const line of chunk.split("\n")) {
        if (line.startsWith("event: ")) event = line.slice(7);
        else if (line.startsWith("data: ")) data += line.slice(6);
      }
      if (data) onEvent(event, JSON.parse(data));
    }
  }
}

async function askServer(question, msg) {
  const logsBox = el("details", "logs", msg);
  logsBox.open = true;
  const summary = el("summary", null, logsBox);
  summary.textContent = "⚙ 도구 호출";
  const typing = el("div", "typing", msg);
  typing.textContent = "Notion·Jira를 찾아보는 중";
  let logCount = 0;

  const res = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, history }),
  });
  // 401 만료·무효 / 403 ADMIN 아님 / 503 인증 서버 장애 — 이 UI는 토큰을 발급받을 수 없으므로 안내만 한다
  if (res.status === 401 || res.status === 403) {
    throw new Error("Gravit 관리자 인증이 필요합니다 (로컬 개발은 GRAVITCHAT_DEV_NO_AUTH=true)");
  }
  if (res.status === 503) throw new Error("인증 서버에 연결할 수 없습니다. 잠시 후 다시 시도하세요");
  if (!res.ok) throw new Error(`서버 응답 ${res.status}`);

  await readSSE(res, (event, data) => {
    if (event === "tool_log") {
      logCount += 1;
      summary.textContent = `⚙ 도구 호출 ${logCount}회`;
      el("div", null, logsBox).textContent = data.message;
      scrollDown();
    } else if (event === "answer") {
      history = data.history;
      typing.remove();
      logsBox.open = false;
      if (data.usage) {
        const u = data.usage;
        el("div", null, logsBox).textContent =
          `📊 토큰 — 입력 ${u.inputTokens} · 출력 ${u.outputTokens} · 캐시 읽기 ${u.cacheReadInputTokens}`;
        summary.textContent = `⚙ 도구 호출 ${logCount}회 · 토큰 ${u.inputTokens + u.outputTokens}`;
      }
      if (logCount === 0 && !data.usage) logsBox.remove();
      renderMarkdown(el("div", "bubble", msg), data.answer);
    } else if (event === "error") {
      typing.remove();
      msg.classList.add("error");
      el("div", "bubble", msg).textContent = data.message;
    }
  });
}

form.onsubmit = async (e) => {
  e.preventDefault();
  const question = input.value.trim();
  if (!question || send.disabled) return;
  input.value = "";
  send.disabled = true;

  const userMsg = addMessage("user", "나");
  el("div", "bubble", userMsg).textContent = question;
  const botMsg = addMessage("assistant", "gravitchat");
  scrollDown();

  try {
    await askServer(question, botMsg);
  } catch (err) {
    botMsg.classList.add("error");
    el("div", "bubble", botMsg).textContent = `요청 실패: ${err.message}`;
  } finally {
    send.disabled = false;
    input.focus();
    scrollDown();
  }
};
