// managed by project-template: change it upstream

/** A row or input that belongs to one tenant; repositories filter by its tenantId (SEC-2). */
export type TenantScoped<T> = T & { tenantId: string };
