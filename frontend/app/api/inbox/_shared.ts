/**
 * Inbox routes use the shared session and request helpers in `app/api/_shared`.
 * This module keeps the existing local import path stable.
 */
export {
  getSessionToken,
  invalidBodyResponse,
  readJsonObject,
  unauthorizedResponse,
} from "../_shared";
