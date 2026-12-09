import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { api, NaoAutenticado, type Usuario } from "./api";
import Layout from "./components/Layout";
import { Avisos } from "./components/ui/avisos";
import EmConstrucao from "./pages/EmConstrucao";
import Acompanhar from "./pages/Acompanhar";
import ConstrutorEditor from "./pages/ConstrutorEditor";
import ConstrutorLista from "./pages/ConstrutorLista";
import Preencher from "./pages/Preencher";
import Processos from "./pages/Processos";
import Login from "./pages/Login";
import MinhasTarefas from "./pages/MinhasTarefas";
import PedidoDetalhe from "./pages/PedidoDetalhe";
import Emails from "./pages/Emails";
import LogAcessos from "./pages/LogAcessos";
import Protocolos from "./pages/Protocolos";
import ProtocoloSuporte from "./pages/ProtocoloSuporte";
import Usuarios from "./pages/Usuarios";

export default function App() {
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);

  const carregar = useCallback(async () => {
    setCarregando(true);
    setErro(null);
    try {
      setUsuario(await api.me());
    } catch (e) {
      setUsuario(null);
      if (!(e instanceof NaoAutenticado)) setErro("Não foi possível falar com o servidor.");
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const sair = async () => {
    await api.logout();
    setUsuario(null);
  };

  if (carregando) return null;
  if (!usuario) return <Login erroInicial={erro} aoEntrar={setUsuario} />;

  return (
    <>
    <Avisos />
    <Routes>
      <Route element={<Layout usuario={usuario} aoSair={sair} />}>
        <Route index element={<Navigate to="/processos" replace />} />
        <Route path="processos" element={<Processos usuario={usuario} />} />
        <Route path="processos/:codigo" element={<Preencher />} />
        <Route path="tarefas" element={<MinhasTarefas />} />
        <Route path="tarefas/:protocolo" element={<PedidoDetalhe modo="tarefa" />} />
        <Route path="acompanhar" element={<Acompanhar />} />
        <Route path="pedidos/:protocolo" element={<PedidoDetalhe />} />
        {usuario.eh_dev && (
          <>
            <Route path="admin" element={<Navigate to="/admin/protocolos" replace />} />
            <Route path="admin/usuarios" element={<Usuarios eu={usuario} />} />
            <Route path="admin/acessos" element={<LogAcessos />} />
            <Route path="admin/emails" element={<Emails />} />
            <Route path="admin/protocolos" element={<Protocolos />} />
            <Route path="admin/protocolos/:protocolo" element={<ProtocoloSuporte />} />
            <Route path="admin/construtor" element={<ConstrutorLista />} />
            <Route path="admin/construtor/:codigo" element={<ConstrutorEditor />} />
            <Route
              path="admin/catalogo"
              element={<EmConstrucao titulo="Fontes de dados" fase={2} />}
            />
            <Route
              path="admin/atencao"
              element={<EmConstrucao titulo="Fila de atenção" fase={5} />}
            />
          </>
        )}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
    </>
  );
}
