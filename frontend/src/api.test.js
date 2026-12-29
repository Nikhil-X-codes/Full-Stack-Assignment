import {beforeEach,afterEach,describe,it,expect,vi} from 'vitest';
import {api,money} from './api';
beforeEach(()=>{vi.stubGlobal('fetch',vi.fn());document.cookie='csrftoken=testtoken';});
afterEach(()=>vi.unstubAllGlobals());
const response=(status,data)=>({status,ok:status>=200&&status<300,json:async()=>data});
describe('API client',()=>{
 it('sends CSRF and cookies with mutations',async()=>{fetch.mockResolvedValue(response(200,{ok:true}));await api('/profile/',{method:'PATCH',body:'{}'});expect(fetch.mock.calls[0][1].headers['X-CSRFToken']).toBe('testtoken');expect(fetch.mock.calls[0][1].credentials).toBe('same-origin');});
 it('refreshes expired access once and retries',async()=>{fetch.mockResolvedValueOnce(response(401,{})).mockResolvedValueOnce(response(200,{})).mockResolvedValueOnce(response(200,{id:1}));expect(await api('/profile/')).toEqual({id:1});expect(fetch.mock.calls.map(c=>c[0])).toEqual(['/api/profile/','/api/auth/refresh/','/api/profile/']);});
 it('reports rate limiting clearly',async()=>{fetch.mockResolvedValue(response(429,{}));await expect(api('/uploads/')).rejects.toThrow('wait a minute');});
 it('keeps multipart boundary browser-managed',async()=>{fetch.mockResolvedValue(response(201,{}));await api('/uploads/',{method:'POST',body:new FormData()});expect(fetch.mock.calls[0][1].headers['Content-Type']).toBeUndefined();});
 it('does not refresh indefinitely',async()=>{fetch.mockResolvedValue(response(401,{detail:'Please sign in again.'}));await expect(api('/profile/')).rejects.toThrow('Please sign in again.');expect(fetch).toHaveBeenCalledTimes(2);});
 it('formats integer paise',()=>{expect(money(0)).toBe('Free');expect(money(49900)).toBe('₹499.00');expect(money(10000000)).toBe('₹1,00,000.00');});
});
