export type ChessColor = 'white' | 'black';

export type FigureName = 'king' | 'queen' | 'rook' | 'bishop' | 'knight' | 'pawn';

export type LobbyStatus = 'waiting' | 'active' | 'finished';

export type MoveType =
  | 'normal'
  | 'capture'
  | 'castling_kingside'
  | 'castling_queenside'
  | 'en_passant'
  | 'promotion'
  | 'capture_promotion';

export type PromotionPiece = 'queen' | 'rook' | 'bishop' | 'knight';

export type UserRole = 'admin' | 'client';

export interface LoginPayload {
  login: string;
  password: string;
}

export interface RegisterPayload {
  login: string;
  password: string;
}

export interface AuthProvidersResponse {
  google_enabled: boolean;
  google_client_id: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface UserResponse {
  id: string;
  login: string;
  email: string | null;
  role: UserRole;
  is_blocked: boolean;
  is_lobby_created: boolean;
  created_at: string;
}

export interface LobbyParticipant {
  id: string;
  login: string;
}

export interface LobbyResponse {
  id: string;
  creator_id: string;
  creator_login: string | null;
  status: LobbyStatus;
  player_white_id: string | null;
  player_white_login: string | null;
  white_ready: boolean;
  player_black_id: string | null;
  player_black_login: string | null;
  black_ready: boolean;
  waiting_players: LobbyParticipant[];
  fen: string;
  turn: ChessColor;
  result: string | null;
  winner_side: ChessColor | null;
  winner_id: string | null;
  winner_login: string | null;
  created_at: string;
  updated_at: string;
}

export interface MoveCreatePayload {
  from_square: string;
  to_square: string;
  promotion_piece?: PromotionPiece | null;
}

export interface MoveResponse {
  id: string;
  lobby_id: string;
  user_id: string;
  figure_id: string;
  from_square: string;
  to_square: string;
  move_type: MoveType;
  promotion_piece: PromotionPiece | null;
  fen_before: string;
  fen_after: string;
  is_check: boolean;
  is_checkmate: boolean;
  created_at: string;
  figure_name: FigureName;
  figure_color: ChessColor;
}

export interface MoveMakeResponse extends MoveResponse {
  lobby_status: LobbyStatus;
  turn: ChessColor;
  result: string | null;
  winner_side: ChessColor | null;
  winner_id: string | null;
  winner_login: string | null;
}

export type LobbyEventType =
  | 'snapshot'
  | 'player_joined'
  | 'player_left'
  | 'side_changed'
  | 'ready_changed'
  | 'game_started'
  | 'move'
  | 'resigned'
  | 'player_disconnected'
  | 'player_reconnected'
  | 'lobby_closed';

export interface DisconnectTimer {
  user_id: string;
  login: string;
  side: ChessColor | null;
  deadline_at: string;
  timeout_seconds: number;
}

export interface LobbySsePayload {
  lobby: LobbyResponse;
  move?: MoveResponse;
  disconnect_timers?: DisconnectTimer[];
  reason?: string;
  message?: string;
}
