import tkinter as tk
import tkinter.font as font
from tkinter import filedialog
import time
import speech_recognition as sr
import os
from pydub import AudioSegment
from pydub.silence import split_on_silence
import threading
import pyaudio
import wave
import pandas as pd
from cryptography.fernet import Fernet

r = sr.Recognizer()

# ------- Recording Class --------
class Test():
    chunk = 1024
    sample_format = pyaudio.paInt16
    channels = 2
    fs = 44100
    frames = []
    filename = "RecordingAudio"

    def __init__(self):
        self.root = tk.Tk()
        self.root.title('Recording')
        self.isrecording = False

        self.root['bg'] = '#272358'
        self.w = 400
        self.h = 200
        self.scn_width = root.winfo_screenwidth()
        self.scn_height = root.winfo_screenheight()
        self.x = (self.scn_width / 2) - (self.w / 2)
        self.y = (self.scn_height / 2) - (self.h / 2)

        self.root.geometry(f'{self.w}x{self.h}+{int(self.x)}+{int(self.y)}')

        self.button1 = tk.Button(self.root, text='Start Recording', bd=5, bg='white', fg='#272358',
                                 font=('times', 12, 'bold'), width=20, command=self.startrecording)
        self.button2 = tk.Button(self.root, text='Stop Recording', bd=5, bg='white', fg='#272358',
                                 font=('times', 12, 'bold'), width=20, command=self.stoprecording)

        self.button1.pack(pady=10)
        self.button2.pack(pady=10)

        self.root.mainloop()

    def startrecording(self):
        self.p = pyaudio.PyAudio()
        self.stream = self.p.open(format=self.sample_format, channels=self.channels, rate=self.fs,
                                  frames_per_buffer=self.chunk, input=True)
        self.isrecording = True
        print('Recording...')
        t = threading.Thread(target=self.record)
        t.start()

    def stoprecording(self):
        self.isrecording = False
        self.root.destroy()
        print('Recording complete')
        self.filename = self.filename + ".wav"
        wf = wave.open(self.filename, 'wb')
        wf.setnchannels(self.channels)
        wf.setsampwidth(self.p.get_sample_size(self.sample_format))
        wf.setframerate(self.fs)
        wf.writeframes(b''.join(self.frames))
        wf.close()

    def record(self):
        while self.isrecording:
            data = self.stream.read(self.chunk)
            self.frames.append(data)


# -------- Transcription & Summary Logic --------

def get_large_audio_transcription(path):
    sound = AudioSegment.from_wav(path)
    chunks = split_on_silence(sound,
                              min_silence_len=500,
                              silence_thresh=sound.dBFS - 14,
                              keep_silence=500)
    folder_name = "audio-chunks"
    if not os.path.isdir(folder_name):
        os.mkdir(folder_name)
    whole_text = ""
    for i, audio_chunk in enumerate(chunks, start=1):
        chunk_filename = os.path.join(folder_name, f"chunk{i}.wav")
        audio_chunk.export(chunk_filename, format="wav")
        with sr.AudioFile(chunk_filename) as source:
            audio_listened = r.record(source)
            try:
                text = r.recognize_google(audio_listened)
            except sr.UnknownValueError as e:
                print("Error:", str(e))
            else:
                text = f"{text.capitalize()}. "
                print(chunk_filename, ":", text)
                whole_text += text

    with open('output.doc', 'w') as out:
        out.write(whole_text)

    return whole_text


def BrowseFile():
    filename = filedialog.askopenfilename(initialdir="/", title="Select Audio File",
                                          filetypes=(("Audio file", "*.wav*"), ("all files", "*.*")))
    if filename:
        full_text = get_large_audio_transcription(filename)
        summary_text = Summary(full_text)
        post_process_save(summary_text)
        show_summary_popup(summary_text)


def Summary(text):
    import spacy
    from spacy.lang.en.stop_words import STOP_WORDS
    from string import punctuation
    from heapq import nlargest

    stopwords = list(STOP_WORDS)
    nlp = spacy.load("en_core_web_sm")
    doc = nlp(text)

    print("\nOriginal Text:", text)

    word_frequencies = {}
    for word in doc:
        if word.text.lower() not in stopwords and word.text.lower() not in punctuation:
            word_frequencies[word.text] = word_frequencies.get(word.text, 0) + 1

    max_frequency = max(word_frequencies.values()) if word_frequencies else 1
    for word in word_frequencies:
        word_frequencies[word] = word_frequencies[word] / max_frequency

    sentence_tokens = [sent for sent in doc.sents]
    sentence_scores = {}
    for sent in sentence_tokens:
        for word in sent:
            if word.text.lower() in word_frequencies:
                sentence_scores[sent] = sentence_scores.get(sent, 0) + word_frequencies[word.text.lower()]

    select_length = max(int(len(sentence_tokens) * 0.3), 1)
    summary = nlargest(select_length, sentence_scores, key=sentence_scores.get)
    final_summary = [sent.text for sent in summary]
    summary_text = ' '.join(final_summary)

    with open('summary.doc', 'w') as out:
        out.write(summary_text)

    print("\nGenerated Summary:", summary_text)
    print("Summary Generated")

    # Encrypt summary file
    if os.path.exists('filekey.key'):
        with open('filekey.key', 'rb') as Mykey:
            key = Mykey.read()
    else:
        key = Fernet.generate_key()
        with open('filekey.key', 'wb') as f:
            f.write(key)

    f = Fernet(key)
    encrypted = f.encrypt(summary_text.encode('utf-8'))
    with open('EncryptedFile.enc', 'wb') as enc_file:
        enc_file.write(encrypted)

    return summary_text


def post_process_save(summary_text):
    # Save to structured files
    df = pd.DataFrame({"Summary": [summary_text]})
    df.to_excel("summary.xlsx", index=False)
    df.to_csv("summary.csv", index=False)
    print("Saved summary.xlsx and summary.csv")


# -------- Popup UI for Summary --------

def show_summary_popup(summary_text):
    popup = tk.Toplevel()
    popup.title("Generated Summary")

    text_widget = tk.Text(popup, wrap='word', width=80, height=15, font=("Times", 12))
    text_widget.insert('1.0', summary_text)
    text_widget.configure(state='disabled')
    text_widget.pack(padx=10, pady=10)

    tk.Button(popup, text="OK", bd=5, bg="#4CAF50", fg="white", font=("Times", 12, "bold"),
              command=popup.destroy).pack(pady=5)


# -------- GUI --------

def clock():
    hour = time.strftime("%I")
    minute = time.strftime("%M")
    second = time.strftime("%S")
    day = time.strftime("%A")
    am_pm = time.strftime("%p")

    my_label.config(text=hour + ":" + minute + ":" + second + " " + am_pm)
    my_label.after(1000, clock)
    my_label2.config(text=day)


# Main Window
root = tk.Tk()
root.geometry("1366x768")
root.title("Meeting Summary Generator")
root['bg'] = '#272358'

buttonFont = font.Font(family='Times', size=16, weight='bold')

my_label = tk.Label(text="", font=("Times", 20, 'bold'), fg="white", bg="#272358")
my_label.place(x=1140, y=600)
my_label2 = tk.Label(text="", font=("Times", 17, 'bold'), fg="white", bg="#272358")
my_label2.place(x=1170, y=650)
clock()

tk.Label(text="Meeting Summary Generator", bg='#272358', fg='white', font=('Times', 40, 'bold')).place(x=425, y=50)
tk.Button(text="Record Audio", bd=10, bg='white', fg='#272358', font=buttonFont, height=1, width=20,
          command=Test).place(x=550, y=250)
tk.Button(text="Browse Audio", bd=10, bg='white', fg='#272358', font=buttonFont, width=20,
          command=BrowseFile).place(x=550, y=400)

root.mainloop()
