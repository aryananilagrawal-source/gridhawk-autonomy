import { create } from 'zustand';
import type { User } from '../types';

interface AuthState {
  token: string | null;
  user: User | null;
  setAuth: (token: string, user: User) => void;
  logout: () => void;
}

const storedToken = typeof window !== 'undefined' ? localStorage.getItem('aerogrid_token') : null;
const storedUser = typeof window !== 'undefined' ? localStorage.getItem('aerogrid_user') : null;

export const useAuthStore = create<AuthState>((set) => ({
  token: storedToken,
  user: storedUser ? (JSON.parse(storedUser) as User) : null,
  setAuth: (token, user) => {
    localStorage.setItem('aerogrid_token', token);
    localStorage.setItem('aerogrid_user', JSON.stringify(user));
    set({ token, user });
  },
  logout: () => {
    localStorage.removeItem('aerogrid_token');
    localStorage.removeItem('aerogrid_user');
    set({ token: null, user: null });
  },
}));
