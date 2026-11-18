/** Organigrama híbrido, mapa de procesos y gap de IA (CWM). */

export type Dara = 'delegar' | 'automatizar' | 'redisenar' | 'abandonar' | 'mantener';
export type UnitKind = 'direccion' | 'area' | 'equipo';
export type StepKind = 'inicio' | 'tarea' | 'accion' | 'decision' | 'espera' | 'aprobacion' | 'fin';
export type LaneKind = 'humano' | 'agente' | 'sistema' | 'externo';
export type ProcessStatus = 'borrador' | 'activo' | 'en_rediseno';
export type AgentRelation = 'responsable' | 'usa';
export type ItemStatus = 'sin_clasificar' | 'abandonar' | 'con_gap' | 'en_objetivo';

export interface OrgMeta {
  levels: Array<{ value: number; key: string; label: string; hint: string }>;
  dara: Array<{ key: Dara; label: string; hint: string }>;
  step_kinds: Array<{ key: StepKind; label: string }>;
  lane_kinds: Array<{ key: LaneKind; label: string }>;
  unit_kinds: Array<{ key: UnitKind; label: string }>;
  dw_level: number;
}

export interface GapMetrics {
  items: number;
  clasificados: number;
  sin_clasificar: number;
  con_gap: number;
  en_objetivo: number;
  a_abandonar: number;
  dw_por_construir: number;
  con_ia_actual: number;
  con_ia_objetivo: number;
  nivel_actual: number | null;
  nivel_objetivo: number | null;
  gap_niveles: number;
  avance_pct: number | null;
  por_dara: Record<Dara, number>;
}

export interface ItemEval {
  dara: Dara | null;
  current_level: number;
  target_level: number;
  gap: number;
  status: ItemStatus;
  needs_dw: boolean;
}

export interface AgentBrief {
  id: string;
  slug: string;
  name: string;
  icon?: string | null;
  status: string;
  mode: string;
  enabled: boolean;
  sonny?: string | null;
}

export interface OrgAlert {
  level: 'error' | 'warning' | 'info' | 'gap';
  rule: string;
  title: string;
  detail: string;
  ref: { type: 'agent' | 'position' | 'process'; id: string };
}

export interface Responsibility {
  id?: string;
  text: string;
  dara: Dara | null;
  current_level: number;
  target_level: number;
  agent_id: string | null;
  dedicacion_pct?: number | null;
}

export type ResponsibilityOut = Responsibility & ItemEval & { agent: AgentBrief | null };

export interface OrgPersonOut {
  id: string;
  full_name: string;
  email?: string | null;
  location?: string | null;
  user_id?: string | null;
  agents: Array<AgentBrief & { relation: AgentRelation }>;
}

export interface OrgPositionOut {
  id: string;
  code: string;
  title: string;
  unit_id: string | null;
  reports_to_id: string | null;
  mission?: string | null;
  description?: string | null;
  responsibilities: ResponsibilityOut[];
  competencies: string[];
  kpis: string[];
  systems: string[];
  sort_order: number;
  people: OrgPersonOut[];
  vacante: boolean;
  metrics: GapMetrics;
}

export interface OrgUnitOut {
  id: string;
  slug: string;
  name: string;
  kind: UnitKind;
  parent_id: string | null;
  description?: string | null;
  sort_order: number;
  personas: number;
  digital_workers: number;
  metrics: GapMetrics;
}

export interface OrgAgentOut extends AgentBrief {
  people: Array<{ person_id: string; name: string; relation: AgentRelation }>;
}

export interface OrgChart {
  units: OrgUnitOut[];
  positions: OrgPositionOut[];
  agents: OrgAgentOut[];
  totals: {
    unidades: number;
    puestos: number;
    personas: number;
    vacantes: number;
    digital_workers: number;
    dw_asignados: number;
  };
  metrics: GapMetrics;
  alerts: OrgAlert[];
}

export interface UnitPayload {
  slug: string;
  name: string;
  kind: UnitKind;
  parent_id: string | null;
  description?: string | null;
}

export interface PositionPayload {
  code: string;
  title: string;
  unit_id: string | null;
  reports_to_id: string | null;
  mission?: string | null;
  description?: string | null;
  responsibilities: Responsibility[];
  competencies: string[];
  kpis: string[];
  systems: string[];
}

export interface PersonPayload {
  full_name: string;
  email?: string | null;
  position_id: string | null;
  location?: string | null;
  agents: Array<{ agent_id: string; relation: AgentRelation }>;
}

export interface Lane {
  key: string;
  name: string;
  kind: LaneKind;
  position_id?: string | null;
  agent_id?: string | null;
  agent?: AgentBrief;
  position_title?: string;
}

export interface StepLink {
  to: string;
  label?: string | null;
}

export interface ProcessStep {
  id?: string;
  key: string;
  name: string;
  kind: StepKind;
  lane_key: string | null;
  description?: string | null;
  dara: Dara | null;
  current_level: number;
  target_level: number;
  agent_id: string | null;
  tools: string[];
  /** Slugs de skills del paso. Si no se envía, el servidor conserva las que tenía. */
  skills?: string[] | null;
  sla?: string | null;
  duration_min?: number | null;
  next: StepLink[];
}

export interface StepSkill {
  slug: string;
  name: string;
  /** El agente del paso tiene la skill concedida. */
  del_agente?: boolean;
}

export type ProcessStepOut = Omit<ProcessStep, 'skills'> & {
  agent: AgentBrief | null;
  agent_from_lane: boolean;
  eval: ItemEval | null;
  skills?: StepSkill[];
  agent_skills?: StepSkill[];
};

export interface ProcessTrackingSummary {
  fuente: string;
  estados: string[];
  id?: string | null;
  estado?: string | null;
}

export interface ProcessFlow {
  pasos: number;
  esperas: number;
  aprobaciones: number;
  decisiones: number;
  traspasos: number;
  traspasos_humano_agente: number;
}

export interface ProcessSummary {
  id: string;
  code: string;
  name: string;
  unit_id: string | null;
  owner_position_id: string | null;
  owner_title: string | null;
  trigger?: string | null;
  description?: string | null;
  frequency?: string | null;
  volume_month?: number | null;
  status: ProcessStatus;
  lanes: Lane[];
  metrics: GapMetrics;
  flow: ProcessFlow;
  alerts: OrgAlert[];
  tracking?: ProcessTrackingSummary | null;
}

export interface ProcessDetail extends ProcessSummary {
  steps: ProcessStepOut[];
  edges: Array<{ from: string; to: string; label: string | null }>;
}

export interface ProcessPayload {
  code: string;
  name: string;
  unit_id: string | null;
  owner_position_id: string | null;
  trigger?: string | null;
  description?: string | null;
  frequency?: string | null;
  volume_month?: number | null;
  status: ProcessStatus;
  lanes: Array<Omit<Lane, 'agent' | 'position_title'>>;
  steps: ProcessStep[];
}

export interface OrgOverview {
  totals: OrgChart['totals'];
  puestos: GapMetrics;
  procesos: GapMetrics;
  global: GapMetrics;
  por_unidad: Array<{
    id: string;
    name: string;
    kind: UnitKind;
    parent_id: string | null;
    metrics: GapMetrics;
    personas: number;
    digital_workers: number;
  }>;
  por_proceso: Array<{ id: string; code: string; name: string; metrics: GapMetrics; flow: ProcessFlow }>;
  alerts: OrgAlert[];
}
