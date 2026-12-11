export interface Paper {
  paper_id: string;
  title?: string;
  authors?: string;
  journal?: string;
  year?: number | string;
  doi?: string;
  license?: string;
  license_url?: string;
  uploaded_by?: string;
  retracted?: boolean;
  retraction_source?: string;
  parse_status?: string;
  total_paragraphs?: number;
}

export interface PaperList {
  count: number;
  papers: Paper[];
}

export interface CurrentUser {
  user_id: string;
  username?: string;
  display_name?: string;
  workspace_id?: string;
  workspaces?: Array<{ workspace_id: string; name?: string }>;
}
