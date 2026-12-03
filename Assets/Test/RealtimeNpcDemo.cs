using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using UnityEngine;

public sealed class RealtimeNpcDemo : MonoBehaviour
{
    [Serializable]
    private class Packet { public string kind; public string value; }
    [SerializeField] private string python = "py";
    private readonly ConcurrentQueue<string> messages = new ConcurrentQueue<string>();
    private readonly Queue<float> samples = new Queue<float>();
    private readonly Dictionary<string, Transform> actors = new Dictionary<string, Transform>();
    private Process bridge;
    private AudioSource source;
    private AudioSource lineSource;
    private AudioClip stream;
    private string speaker = "小禾";
    private string status = "准备就绪";
    private float spokenUntil;

    private void Start()
    {
        Transform cameraView = Camera.main.transform;
        foreach (string actor in new[] { "小宇", "小禾" })
        {
            var body = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            body.name = actor;
            body.transform.SetParent(transform);
            body.transform.position = cameraView.TransformPoint(actor == "小宇" ? -1f : 1f, 0, 4);
            actors.Add(actor, body.transform);
        }
        var emitter = new GameObject("NPC voice");
        emitter.transform.SetParent(transform);
        emitter.transform.position = actors[speaker].position;
        source = emitter.AddComponent<AudioSource>();
        source.spatialBlend = 1;
        source.minDistance = 4;
        lineSource = emitter.AddComponent<AudioSource>();
        lineSource.spatialBlend = source.spatialBlend;
        lineSource.minDistance = source.minDistance;
        source.loop = true;
        stream = AudioClip.Create("NPC voice", 24000, 1, 24000, true, ReadSamples);
        source.clip = stream;
        source.Play();
    }

    private void ReadSamples(float[] target)
    {
        lock (samples)
            for (int i = 0; i < target.Length; i++)
                target[i] = samples.Count > 0 ? samples.Dequeue() : 0;
    }

    private void Connect()
    {
        try
        {
            actors[speaker].localScale = Vector3.one;
            speaker = "小禾";
            source.transform.position = actors[speaker].position;
            lock (samples) samples.Clear();
            spokenUntil = 0;
            var info = new ProcessStartInfo(python, "-u realtime.py") {
                WorkingDirectory = Path.GetFullPath(Path.Combine(Application.dataPath, "../Tools/TTS/多角色实时语音test")),
                UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true,
                RedirectStandardOutput = true, RedirectStandardError = true
            };
            bridge = new Process { StartInfo = info };
            bridge.OutputDataReceived += (_, e) => { if (e.Data != null) messages.Enqueue(e.Data); };
            bridge.ErrorDataReceived += (_, e) => { if (e.Data != null) messages.Enqueue("!" + e.Data); };
            bridge.Start();
            bridge.BeginOutputReadLine();
            bridge.BeginErrorReadLine();
            status = "正在连接豆包…";
        }
        catch (Exception e) { status = e.Message; bridge?.Dispose(); bridge = null; }
    }

    private void Update()
    {
        while (messages.TryDequeue(out string line))
        {
            if (line.StartsWith("!")) { status = line.Substring(1); continue; }
            Packet packet = JsonUtility.FromJson<Packet>(line);
            switch (packet.kind)
            {
                case "switch":
                    lock (samples) samples.Clear();
                    actors[speaker].localScale = Vector3.one;
                    speaker = packet.value;
                    source.transform.position = actors[speaker].position;
                    if (bridge != null && !bridge.HasExited) bridge.StandardInput.WriteLine("ok");
                    break;
                case "audio":
                    byte[] pcm = Convert.FromBase64String(packet.value);
                    lock (samples)
                    {
                        for (int i = 0; i + 1 < pcm.Length; i += 2)
                            samples.Enqueue((short)(pcm[i] | pcm[i + 1] << 8) / 32768f);
                        spokenUntil = Time.unscaledTime + samples.Count / 24000f;
                    }
                    break;
                case "line":
                    byte[] bytes = Convert.FromBase64String(packet.value);
                    float[] lineSamples = new float[bytes.Length / 2];
                    for (int i = 0; i < lineSamples.Length; i++)
                        lineSamples[i] = BitConverter.ToInt16(bytes, i * 2) / 32768f;
                    lineSource.clip = AudioClip.Create(speaker, lineSamples.Length, 1, 24000, false);
                    lineSource.clip.SetData(lineSamples, 0);
                    lineSource.Play();
                    break;
                case "clear":
                    lock (samples) samples.Clear();
                    spokenUntil = 0;
                    break;
                default: status = packet.value; break;
            }
        }
        if (lineSource.clip != null && !lineSource.isPlaying)
        {
            Destroy(lineSource.clip);
            lineSource.clip = null;
            if (bridge != null && !bridge.HasExited) bridge.StandardInput.WriteLine("played");
        }
        bool speaking = lineSource.isPlaying || Time.unscaledTime < spokenUntil;
        float bounce = speaking ? Mathf.Abs(Mathf.Sin(Time.unscaledTime * 10)) * .09f : 0;
        actors[speaker].localScale = Vector3.one + Vector3.up * bounce;
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(new Rect(20, 20, 540, 160), GUI.skin.box);
        GUILayout.Label("左边是小宇，右边是小禾　｜　当前发言人：" + speaker);
        GUILayout.Label(status);
        if (bridge == null || bridge.HasExited)
            if (GUILayout.Button("开始语音对话")) { bridge?.Dispose(); Connect(); }
        GUILayout.EndArea();
    }

    private void OnDestroy()
    {
        if (bridge != null)
        {
            if (!bridge.HasExited)
            {
                bridge.StandardInput.Close();
                if (!bridge.WaitForExit(1200)) bridge.Kill();
            }
            bridge.Dispose();
        }
        if (stream != null) Destroy(stream);
        if (lineSource != null && lineSource.clip != null) Destroy(lineSource.clip);
    }
}
