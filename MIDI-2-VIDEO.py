import tkinter as tk
from tkinter import filedialog, messagebox
import mido
import threading
import time
import os

class SevenSegment:
    """
    A class to draw a 7-segment display on a tkinter canvas.
    """
    def __init__(self, canvas, x, y, size=50, color="#39ff14"):
        self.canvas = canvas
        self.x = x
        self.y = y
        self.size = size
        self.color = color
        self.segments = {}
        self.create_segments()

    def create_segments(self):
        # Segment definitions (relative coordinates)
        #       A
        #     -----
        #  F |     | B
        #     --G--
        #  E |     | C
        #     -----
        #       D
        
        l = self.size
        w = self.size // 5  # Width of segment
        
        # Points for hexagons/polygons
        # Horizontal segments (A, G, D)
        h_seg = [
            (0, 0), (w, -w), (l-w, -w), (l, 0), (l-w, w), (w, w)
        ]
        # Vertical segments (F, B, E, C)
        v_seg = [
            (0, 0), (w, w), (w, l-w), (0, l), (-w, l-w), (-w, w)
        ]

        def offset(points, dx, dy):
            return [(px + dx + self.x, py + dy + self.y) for px, py in points]

        self.segments['a'] = self.canvas.create_polygon(offset(h_seg, w, 0), fill="", outline="")
        self.segments['b'] = self.canvas.create_polygon(offset(v_seg, l, w), fill="", outline="")
        self.segments['c'] = self.canvas.create_polygon(offset(v_seg, l, l + 2*w), fill="", outline="")
        self.segments['d'] = self.canvas.create_polygon(offset(h_seg, w, 2*l + 2*w), fill="", outline="")
        self.segments['e'] = self.canvas.create_polygon(offset(v_seg, 0, l + 2*w), fill="", outline="")
        self.segments['f'] = self.canvas.create_polygon(offset(v_seg, 0, w), fill="", outline="")
        self.segments['g'] = self.canvas.create_polygon(offset(h_seg, w, l + w), fill="", outline="")

    def set_value(self, val):
        # Map digits to segments
        maps = {
            0: ['a', 'b', 'c', 'd', 'e', 'f'],
            1: ['b', 'c'],
            2: ['a', 'b', 'd', 'e', 'g'],
            3: ['a', 'b', 'c', 'd', 'g'],
            4: ['b', 'c', 'f', 'g'],
            5: ['a', 'c', 'd', 'f', 'g'],
            6: ['a', 'c', 'd', 'e', 'f', 'g'],
            7: ['a', 'b', 'c'],
            8: ['a', 'b', 'c', 'd', 'e', 'f', 'g'],
            9: ['a', 'b', 'c', 'd', 'f', 'g'],
            ' ': [] # Blank
        }
        
        active = maps.get(val, [])
        for seg_name, seg_id in self.segments.items():
            if seg_name in active:
                self.canvas.itemconfig(seg_id, fill=self.color, outline=self.color)
            else:
                self.canvas.itemconfig(seg_id, fill="#111111", outline="#111111") # Dim segment

class MidiApp:
    def __init__(self, root):
        self.root = root
        self.root.title("MIDI-2-VIDEO")
        self.root.configure(bg="black")
        
        # Get screen dimensions
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        # Set window size to approximately 1/2 of the screen
        window_width = screen_width // 2
        window_height = screen_height // 3
        self.root.geometry(f"{window_width}x{window_height}")

        # State
        self.active_notes = {} # Dict {note: velocity}
        self.recording = False
        self.midi_file = mido.MidiFile()
        self.midi_track = mido.MidiTrack()
        self.midi_file.tracks.append(self.midi_track)
        self.start_time = 0
        self.input_port = None
        self.running = True
        self.last_msg_time = 0

        # Styles
        self.bg_color = "black"
        self.fg_color = "#39ff14" # Terminator Green
        self.font_style = ("Courier", 24, "bold")
        self.btn_font_style = ("Courier", 14, "bold")

        # UI Elements
        
        # Title
        self.title_label = tk.Label(root, text="MIDI-2-VIDEO", bg=self.bg_color, fg=self.fg_color, font=("Courier", 30, "bold"))
        self.title_label.pack(side=tk.TOP, pady=10)

        # Canvas for notes (Middle)
        self.canvas = tk.Canvas(root, bg="black", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Bottom Frame
        self.bottom_frame = tk.Frame(root, bg=self.bg_color)
        self.bottom_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=10)

        # Status Label (Bottom Left)
        self.status_label = tk.Label(self.bottom_frame, text="Initializing...", bg=self.bg_color, fg=self.fg_color, font=self.btn_font_style)
        self.status_label.pack(side=tk.LEFT)

        # Record Button (Bottom Right - or near it)
        self.record_btn = tk.Button(self.bottom_frame, text="RECORD: OFF", command=self.toggle_record, 
                                    bg="gray", fg="black", font=self.btn_font_style, activebackground=self.fg_color)
        self.record_btn.pack(side=tk.RIGHT)

        # MIDI Setup
        self.setup_midi()
        
        # Start polling loop
        self.poll_midi()

    def setup_midi(self):
        try:
            inputs = mido.get_input_names()
            if not inputs:
                self.status_label.config(text="NO DEVICE DETECTED")
                return

            # Just pick the first one for now
            port_name = inputs[0]
            self.input_port = mido.open_input(port_name)
            self.status_label.config(text=f"DEVICE: {port_name}")
            
        except Exception as e:
            self.status_label.config(text=f"ERROR: {str(e)}")

    def poll_midi(self):
        if self.input_port:
            for msg in self.input_port.iter_pending():
                self.handle_midi_message(msg)
        
        self.update_display()
        if self.running:
            self.root.after(10, self.poll_midi)

    def handle_midi_message(self, msg):
        if msg.type == 'note_on' and msg.velocity > 0:
            self.active_notes[msg.note] = msg.velocity
        elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
            self.active_notes.pop(msg.note, None)
        
        if self.recording:
            # Calculate delta time
            now = time.time()
            delta = int((now - self.last_msg_time) * 1000) 
            self.last_msg_time = now
            
            # Filter out realtime messages and only record channel messages
            if not msg.is_realtime and msg.type in ['note_on', 'note_off', 'control_change', 'program_change', 'pitchwheel', 'aftertouch', 'polytouch']:
                # Copy message and set time
                new_msg = msg.copy()
                new_msg.time = delta 
                self.midi_track.append(new_msg)

    def update_display(self):
        self.canvas.delete("all")
        
        notes = sorted(list(self.active_notes.keys()))
        notes = sorted(list(self.active_notes.keys()))
        
        # Always draw piano
        self.draw_piano()

        if not notes:
            return

        # Dynamic Scaling
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        
        # Static Sizing
        # Fixed size relative to height, small enough to not overlap
        digit_size = canvas_height * 0.12 
        digit_size = max(15, digit_size) # Minimum size

        # Spacing
        digit_spacing = digit_size * 0.2 # Tighter digits within a number
        group_width = digit_size * 3 + digit_spacing * 2
        number_spacing = group_width + (digit_size * 4) # Increased gap between groups
        
        total_width = (len(notes) * number_spacing) - (digit_size * 2) # Subtract the last gap
        
        # Centering
        start_x = (canvas_width - total_width) / 2
        # Position notes in the upper area (higher up)
        y = (canvas_height * 0.2) - (digit_size / 2)

        for i, note in enumerate(notes):
            x = start_x + (i * number_spacing)
            
            # Draw 3 digits for note number (0-127)
            s_val = f"{note:03d}"
            
            # Digit 1 (Hundreds)
            d1 = SevenSegment(self.canvas, x, y, size=digit_size, color=self.fg_color)
            d1.set_value(int(s_val[0]))
            
            # Digit 2 (Tens)
            d2 = SevenSegment(self.canvas, x + digit_size + digit_spacing, y, size=digit_size, color=self.fg_color)
            d2.set_value(int(s_val[1]))
            
            # Digit 3 (Ones)
            d3 = SevenSegment(self.canvas, x + (digit_size + digit_spacing) * 2, y, size=digit_size, color=self.fg_color)
            d3.set_value(int(s_val[2]))

            # Velocity Display
            velocity = self.active_notes[note]
            vel_x = x + group_width / 2
            vel_y = y + digit_size * 1.8 # Position below the number
            self.canvas.create_text(vel_x, vel_y, text=f"{velocity}", fill="red", font=("Courier", int(digit_size/2), "bold"))



    def draw_piano(self):
        # Draw piano keyboard at the bottom
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        
        # Piano parameters
        start_note = 0 # C-1 (Full MIDI range)
        end_note = 127 # G9
        total_notes = end_note - start_note + 1
        
        # Count white keys to determine width
        white_key_count = 0
        for i in range(start_note, end_note + 1):
            if i % 12 in [0, 2, 4, 5, 7, 9, 11]: # C, D, E, F, G, A, B
                white_key_count += 1
                
        if white_key_count == 0: return

        key_width = canvas_width / white_key_count
        key_height = canvas_height * 0.2
        black_key_height = key_height * 0.6
        black_key_width = key_width * 0.6
        start_y = canvas_height - key_height
        
        # Draw White Keys first
        current_x = 0
        white_key_positions = {} # Map note to x coordinate
        
        for note in range(start_note, end_note + 1):
            note_in_octave = note % 12
            is_white = note_in_octave in [0, 2, 4, 5, 7, 9, 11]
            
            if is_white:
                fill_color = "black"
                if note in self.active_notes:
                    fill_color = self.fg_color
                
                self.canvas.create_rectangle(current_x, start_y, current_x + key_width, start_y + key_height, 
                                           outline=self.fg_color, fill=fill_color)
                white_key_positions[note] = current_x
                current_x += key_width

        # Draw Black Keys
        for note in range(start_note, end_note + 1):
            note_in_octave = note % 12
            is_black = note_in_octave in [1, 3, 6, 8, 10]
            
            if is_black:
                # Find position relative to previous white key
                # Black keys are usually between white keys.
                # C# (1) is between C (0) and D (2)
                prev_white = note - 1
                if prev_white in white_key_positions:
                    x = white_key_positions[prev_white] + (key_width * 0.7)
                    
                    fill_color = "black"
                    outline_color = self.fg_color
                    
                    if note in self.active_notes:
                        fill_color = self.fg_color
                    
                    self.canvas.create_rectangle(x, start_y, x + black_key_width, start_y + black_key_height,
                                               outline=outline_color, fill=fill_color)

    def toggle_record(self):
        if not self.recording:
            # Start recording
            self.recording = True
            self.record_btn.config(text="RECORD: ON", bg="red", fg="white")
            self.midi_file = mido.MidiFile()
            self.midi_track = mido.MidiTrack()
            self.midi_file.tracks.append(self.midi_track)
            
            # Set Tempo to 120 BPM
            tempo = mido.bpm2tempo(120)
            self.midi_track.append(mido.MetaMessage('set_tempo', tempo=tempo))
            
            self.last_msg_time = time.time()
        else:
            # Stop recording
            self.recording = False
            self.record_btn.config(text="RECORD: OFF", bg="gray", fg="black")
            self.save_midi_file()

    def save_midi_file(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".mid",
            filetypes=[("MIDI files", "*.mid"), ("All files", "*.*")]
        )
        if filename:
            try:
                self.midi_file.save(filename)
                messagebox.showinfo("Success", f"Saved to {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save: {e}")

    def on_closing(self):
        self.running = False
        if self.input_port:
            self.input_port.close()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = MidiApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()
