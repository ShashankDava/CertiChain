import axios from 'axios';
export const api = axios.create({baseURL:'/api',xsrfCookieName:'csrf_access_token',xsrfHeaderName:'X-CSRF-TOKEN'});
export const errorText = error => error.response?.data?.message || error.response?.data?.msg || error.shortMessage || error.message || 'Request failed';
export async function wallet() {
  const ethereum = window.ethereum?.providers?.find(provider => provider.isMetaMask) || window.ethereum;
  if (!ethereum) throw new Error('Open this site in a browser with MetaMask installed to connect a wallet.');
  const {BrowserProvider} = await import("ethers");
  const provider = new BrowserProvider(ethereum);
  await provider.send('eth_requestAccounts', []);
  return provider.getSigner();
}
export async function registryContract() {
  const {data} = await api.get('/chain');
  const signer = await wallet();
  if ((await signer.provider.getNetwork()).chainId !== BigInt(data.chainId)) {
    throw new Error('Switch MetaMask to the CertiChain local network (chain ID 31337).');
  }
  const {Contract} = await import("ethers");
  return new Contract(data.address,data.abi,signer);
}
export const compact = value => value && value.length > 22 ? value.slice(0,10)+'…'+value.slice(-7) : value || '—';
export const dateText = value => value ? new Date(value).toLocaleDateString(undefined,{year:'numeric',month:'short',day:'numeric'}) : '—';