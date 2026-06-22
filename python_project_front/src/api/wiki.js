import request from "../utils/request";

export function getWikiCategories() {
  return request({
    url: "/wiki/categories",
    method: "get",
  });
}

export function createWikiCategory(data) {
  return request({
    url: "/wiki/categories",
    method: "post",
    data,
  });
}

export function getWikiEntries(params = {}) {
  return request({
    url: "/wiki/entries",
    method: "get",
    params,
  });
}

export function createWikiEntry(data) {
  return request({
    url: "/wiki/entries",
    method: "post",
    data,
  });
}

export function getWikiEntry(entryId) {
  return request({
    url: `/wiki/entries/${entryId}`,
    method: "get",
  });
}

export function updateWikiEntry(entryId, data) {
  return request({
    url: `/wiki/entries/${entryId}`,
    method: "put",
    data,
  });
}

export function deleteWikiEntry(entryId) {
  return request({
    url: `/wiki/entries/${entryId}`,
    method: "delete",
  });
}

export function getWikiEntryVersions(entryId) {
  return request({
    url: `/wiki/entries/${entryId}/versions`,
    method: "get",
  });
}

export function restoreWikiEntryVersion(entryId, versionId) {
  return request({
    url: `/wiki/entries/${entryId}/versions/${versionId}/restore`,
    method: "post",
  });
}

export function rebuildWikiEntryIndex(entryId) {
  return request({
    url: `/wiki/entries/${entryId}/reindex`,
    method: "post",
  });
}
