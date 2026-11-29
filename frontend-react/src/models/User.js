
import BaseModel from "./BaseModel";
import { ROLES, ROLE_HOME, ROUTES } from "../utils/constants";

const ROLE_LABELS = Object.freeze({
  [ROLES.STUDENT]: "Student",
  [ROLES.RECEPTION]: "Reception",
  [ROLES.LIBRARIAN]: "Librarian",
  [ROLES.ADMIN]: "Administrator",
});

export default class User extends BaseModel {
  #name;
  #email;
  #role;
  #status;

  constructor(data = {}) {
    super({
      id: data.id,
      createdAt: BaseModel.readField(data, "createdAt", "created_at"),
    });

    this.#name = data.name ?? data.full_name ?? "";
    this.#email = data.email ?? "";
    this.#role = String(data.role ?? ROLES.STUDENT).toLowerCase();
    this.#status =
      data.status ?? (data.is_active === false ? "inactive" : "active");
  }

  get name() {
    return this.#name;
  }

  get email() {
    return this.#email;
  }

  get role() {
    return this.#role;
  }

  get status() {
    return this.#status;
  }

  isActive() {
    return this.#status === "active";
  }

  isStudent() {
    return this.#role === ROLES.STUDENT;
  }

  isReception() {
    return this.#role === ROLES.RECEPTION;
  }

  isLibrarian() {
    return this.#role === ROLES.LIBRARIAN;
  }

  isAdmin() {
    return this.#role === ROLES.ADMIN;
  }

  hasRole(allowedRoles = []) {
    return allowedRoles.includes(this.#role);
  }

  getRoleLabel() {
    return ROLE_LABELS[this.#role] ?? "User";
  }

  getHomeRoute() {
    return ROLE_HOME[this.#role] ?? ROUTES.LOGIN;
  }

  getInitials() {
    return this.#name
      .split(" ")
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join("");
  }

  toPlainObject() {
    return {
      id: this.id,
      name: this.#name,
      email: this.#email,
      role: this.#role,
      status: this.#status,
    };
  }
}
