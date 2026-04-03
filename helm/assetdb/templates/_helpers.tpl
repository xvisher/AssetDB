{{/*
Common labels applied to all resources.
*/}}
{{- define "assetdb.labels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels — used in Deployments and Services.
*/}}
{{- define "assetdb.selectorLabels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Image reference helper.
*/}}
{{- define "assetdb.image" -}}
{{ .Values.image.repository }}:{{ .Values.image.tag }}
{{- end }}

{{/*
envFrom pointing at the shared secret.
*/}}
{{- define "assetdb.envFrom" -}}
envFrom:
  - secretRef:
      name: {{ .Values.global.secretName }}
{{- end }}
