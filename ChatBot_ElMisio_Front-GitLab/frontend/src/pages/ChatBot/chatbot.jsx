import Lottie from "lottie-react";
import animationData from "../../assets/animations/loading_animation.json";
import { useChatMutation } from "../../components/config/connection/service/Chat/BotPetition.jsx";
import { useState, useRef, useEffect } from "react";
import { getUserData } from "../../components/config/Auth/Encode.jsx";

const ChatBot = () => {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [displayedAnswer, setDisplayedAnswer] = useState("");
  const [sendQuestion, { isLoading }] = useChatMutation();
  const [responseQuestion, setResponseQuestion] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const chatEndRef = useRef(null);
  const user = getUserData();

  const [conversationId, setConversationId] = useState(null);

  // Armar el payload con o sin conversation_id
  const buildPayload = () => ({
    question,
    user_id: String(user.idUser),
    ...(conversationId != null ? { conversation_id: conversationId } : {})
  });

  useEffect(() => {
    if (!answer) {
      setDisplayedAnswer("");
      return;
    }
    let words = answer.split(" ");
    let current = "";
    let i = 0;
    setDisplayedAnswer("");
    const interval = setInterval(() => {
      current += (i === 0 ? "" : " ") + words[i];
      setDisplayedAnswer(current);
      i++;
      if (i >= words.length) clearInterval(interval);
    }, 60);
    return () => clearInterval(interval);
  }, [answer]);

  // Manejar el envio de la pregunta al ChatBot
  const handleSend = async () => {
    if (!question.trim()) return;
    try {
      
      // Arma el payload y lo envia al ChatBot
      const response = await sendQuestion(buildPayload()).unwrap();

      // Guardar el conversation_id si viene
      if (response?.conversation_id != null && response.conversation_id !== conversationId) {
        setConversationId(response.conversation_id);
      }

      setAnswer(response?.answer ?? "");
      setChatHistory(prev => [
        ...prev,
        {
          question: response?.question ?? question,
          answer: response?.answer ?? ""
        }
      ]);
      setQuestion("");
    } catch (e) {
      setAnswer("Error al obtener respuesta.");
      setDisplayedAnswer("Error al obtener respuesta.");
      setChatHistory(prev => [
        ...prev,
        { question, answer: "Error al obtener respuesta." }
      ]);
      setQuestion("");
    }
  };

  const handleInputKeyDown = (e) => {
    if (e.key === "Enter") handleSend();
  };

  useEffect(() => {
    if (chatEndRef.current) {
      chatEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [chatHistory]);

  return (
    <>
      <div
        className="col-12 p-0 d-flex flex-column align-items-center"
        style={{
          minHeight: "80vh",
          padding: "1rem",
          justifyContent: "flex-start"
        }}
      >
        <div
          className={`fade-transition ${
            chatHistory.length > 0 ? "fade-hidden" : ""
          } d-flex flex-column align-items-center justify-content-center`}
          style={{
            height: "100%"
          }}
        >
          <p className="fw-bolder">
            Hola {user ? <>¡Bienvenido {user.nick}!</> : <>Cargando...</>}, ¿en
            qué podemos ayudarte hoy?
          </p>
          <div className="col-6 d-flex flex-wrap justify-content-center gap-2">
            <button className="d-flex col-4">
              Boleto Estatal Estudiantil Gratuito
            </button>
            <button className="d-flex col-4">Misiones Inversiones</button>
            <button className="d-flex col-4">
              Productos de la agricultura familiar
            </button>
            <button className="d-flex col-4">
              REGIMI – Registro Industrial de la Provincia
            </button>
            <button className="d-flex col-4">Plataforma Guacurarí</button>
            <button className="d-flex col-4">
              Sistema Integrado de Administración de Personal (SIAP)
            </button>
          </div>

          {isLoading && (
            <div className="d-flex justify-content-center my-3">
              <Lottie
                animationData={animationData}
                style={{ height: 100, width: 100 }}
              />
            </div>
          )}
        </div>

        <div
          className={`col-6 border-end d-flex flex-column p-3 fade-transition ${
            chatHistory.length === 0 ? "fade-hidden" : ""
          }`}
          style={{
            maxHeight: "40vh",
            overflowY: "auto",
            background: "#f8f9fa",
            width: "100%",
            marginBottom: "1rem"
          }}
        >
          <h5 className="fw-bold mb-3">Conversación</h5>
          {chatHistory.map((msg, idx) => (
            <div key={idx} className="mb-3">
              <div className="fw-bolder small text-secondary">Pregunta:</div>
              <div className="border rounded p-2 bg-light small">
                {msg.question}
              </div>
              <div className="fw-bolder small text-secondary mt-1">
                Respuesta:
              </div>
              <div className="border rounded p-2 bg-white small">
                {idx === chatHistory.length - 1 ? displayedAnswer : msg.answer}
              </div>
            </div>
          ))}
          <div ref={chatEndRef} />
        </div>

        <div className="col-12 d-flex justify-content-center align-items-center mb-3">
          <input
            className="col-8 me-2"
            type="text"
            style={{ height: "30px" }}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={handleInputKeyDown}
            placeholder="Escribe tu pregunta..."
            disabled={isLoading}
          />
          <button onClick={handleSend} disabled={isLoading || !question.trim()}>
            {isLoading ? "Enviando..." : "Enviar"}
          </button>
        </div>
        <div className="mb-3 d-flex gap-2">
          <button>Sugerencias</button>
          <button>Soporte</button>
          <button>Digital Factory</button>
        </div>
      </div>
    </>
  );
};
export default ChatBot;

