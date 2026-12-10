import http from 'k6/http';
import { sleep } from 'k6';

const API = 'http://app:8000';
const cenario = __ENV.CENARIO || 'normal';

const cenarios = {
  // 1 cliente navegando e comprando
  normal: { executor: 'constant-vus', vus: 1, duration: '12h', exec: 'normal' },
  // 100 clientes pagando ao mesmo tempo: forma fila no gateway
  latencia: { executor: 'constant-vus', vus: 100, duration: '3m', exec: 'latencia' },
  // 20 requisições por segundo, 40% com dados inválidos: erro 500
  erros: { executor: 'constant-arrival-rate', rate: 20, timeUnit: '1s', duration: '2m', preAllocatedVUs: 50, exec: 'erros' },
  // 20 clientes pedindo relatórios pesados: satura a CPU
  saturacao: { executor: 'constant-vus', vus: 20, duration: '2m', exec: 'saturacao' },
};

export const options = { scenarios: { [cenario]: cenarios[cenario] } };

export function normal() {
  const r = Math.random();
  if (r < 0.6) http.get(`${API}/produtos`);
  else if (r < 0.85) http.get(`${API}/produtos/${1 + Math.floor(Math.random() * 6)}`);
  else http.post(`${API}/checkout`);
  sleep(0.05 + Math.random() * 0.25);
}

export function latencia() {
  http.post(`${API}/checkout`);
}

export function erros() {
  const valor = Math.random() < 0.4 ? 0 : 1; // 0 aciona o bug da API
  if (Math.random() < 0.8) http.get(`${API}/produtos?por_pagina=${valor}`);
  else http.post(`${API}/checkout?parcelas=${valor}`);
}

export function saturacao() {
  http.get(`${API}/relatorio`);
}
