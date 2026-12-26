export interface ADUser {
  username: string;
  givenName: string;
  sn: string;
  displayName: string;
  mail: string;
  enabled: boolean;
  uac: number;
  groups: string[];
  dn: string;
}

export interface OrganizationalUnit {
  ou: string;
  dn: string;
}

export interface ADGroup {
  name: string;
  sam_account_name: string;
  description: string;
  dn: string;
  members_count: number;
  members: string[];
}

export interface AuditLog {
  id: number;
  admin_user: string;
  action: string;
  target_object: string;
  status: 'SUCCESS' | 'FAILED';
  ip_address: string | null;
  details: string | null;
  created_at: string;
}

export interface LoginResponse {
  access_token: string;
  user: {
    username: string;
    displayName: string;
    mail: string;
    groups: string[];
  };
}