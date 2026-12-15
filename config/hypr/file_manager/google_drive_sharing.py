"""Manage general link access to one Google Drive item with its existing OAuth grant."""
import json
import re
import urllib.error
import urllib.request
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit


class SharingError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class DriveSharing:
    def __init__(self, token, item_id):
        if not token or not re.fullmatch(r'[A-Za-z0-9_-]+', item_id):
            raise SharingError('Google Drive could not identify this item. Refresh the folder and try again.')
        self.token = token
        self.item_id = item_id
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, suffix='', *, method='GET', data=None, **params):
        params['supportsAllDrives'] = 'true'
        url = 'https://www.googleapis.com/drive/v3/files/' + self.item_id + suffix + '?' + urlencode(params)
        req = urllib.request.Request(url, method=method, data=json.dumps(data).encode() if data is not None else None,
                                     headers={'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json'})
        try:
            with self.opener.open(req, timeout=20) as response:
                raw = response.read(1024 * 1024)
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as error:
            try:
                detail = json.loads(error.read(16384))['error']
                reasons = {entry.get('reason') for entry in detail.get('errors', [])}
            except (KeyError, ValueError, TypeError, AttributeError):
                reasons = set()
            if reasons & {'cannotModifyInheritedTeamDrivePermission', 'cannotModifyInheritedPermission'}:
                raise SharingError('This item inherits link access. Change sharing on its parent folder in Google Drive.') from None
            if error.code == 401:
                raise SharingError('Google sign-in has expired. Reconnect My Google Drive and try again.') from None
            if error.code == 403:
                raise SharingError('Google blocked this sharing change. Check your sharing permissions and any organization policy in Drive.') from None
            if error.code == 404:
                raise SharingError('This item is unavailable on Google Drive. Wait for its upload or refresh the folder.') from None
            raise SharingError('Google could not confirm the sharing change. Check Drive and try again.') from None
        except (OSError, ValueError):
            raise SharingError('Could not reach Google to confirm sharing. Check your connection and try again.') from None

    def link_permissions(self):
        params = dict(fields='nextPageToken,permissions(id,type,role,view,allowFileDiscovery,permissionDetails(inherited))', pageSize=100)
        public = []
        while True:
            page = self.request('/permissions', **params)
            if not isinstance(page.get('permissions'), list):
                raise SharingError('Google could not confirm the sharing change. Check Drive and try again.')
            public.extend(p for p in page['permissions'] if p.get('type') == 'anyone' and p.get('view') != 'published')
            if not page.get('nextPageToken'):
                return public
            params['pageToken'] = page['nextPageToken']

    def link(self, item):
        url = urlsplit(item.get('webViewLink', ''))
        if url.scheme != 'https' or url.hostname not in ('drive.google.com', 'docs.google.com', 'sheets.google.com',
                                                          'slides.google.com', 'forms.google.com'):
            url = urlsplit('https://drive.google.com/open?' + urlencode({'id': self.item_id}))
        query = parse_qsl(url.query, keep_blank_values=True)
        if item.get('resourceKey') and not any(k.lower() == 'resourcekey' for k, _ in query):
            query.append(('resourcekey', item['resourceKey']))
        return urlunsplit(url._replace(query=urlencode(query)))

    def apply(self, access):
        if access not in ('link', 'private'):
            raise SharingError('Choose a Google Drive sharing option.')
        item = self.request(fields='webViewLink,resourceKey,capabilities(canShare),trashed')
        if item.get('trashed'):
            raise SharingError('This item is in the Google Drive trash.')
        public = self.link_permissions()
        def viewer_link(p):
            return p.get('role') == 'reader' and not p.get('allowFileDiscovery', False)
        changes = [p for p in public if access == 'private' or not viewer_link(p)]
        create = access == 'link' and not public
        if changes or create:
            if any(d.get('inherited') for p in changes for d in p.get('permissionDetails', [])):
                raise SharingError('This item inherits link access. Change sharing on its parent folder in Google Drive.')
            if not item.get('capabilities', {}).get('canShare'):
                raise SharingError('Your account cannot change sharing for this item.')
            grant = dict(role='reader', allowFileDiscovery=False)
            for perm in changes:
                target = '/permissions/' + quote(perm['id'], safe='')
                if access == 'private':
                    self.request(target, method='DELETE')
                else:
                    self.request(target, method='PATCH', data=grant, fields='id')
            if create:
                self.request('/permissions', method='POST', data=dict(type='anyone', **grant), fields='id')
            public = self.link_permissions()
        if access == 'private' and not public:
            return {'access': 'private'}
        if access == 'link' and public and all(viewer_link(p) for p in public):
            return {'access': 'link', 'url': self.link(item)}
        raise SharingError('Google could not confirm the sharing change. Check Drive and try again.')
