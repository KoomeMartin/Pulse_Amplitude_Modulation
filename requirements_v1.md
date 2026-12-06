I need you to help me build and application that will help me experiment using and understanding Pulse Amplitude Modulation(what you might find in a wire) and Frequency Shift Keying(what is used in radio frequnecies)

It needs to have the following:

- Have 2 tabs; Tab 1 will include the modulation controls and Tab 2 will have the spectra analyzer as desribed in requirements_xform_powerspec_v2.txt document 

- For Tab 1 Functionalities:
  - User should be able to select between 2 and 4 level PAM signalling 
  - Input/Output/data files should  be 48kHz sampled .wav files 
  - Samples represented with 16 bit signed integer and maximu value should be 2/3 of full range 
  - I should be able to investigate different pulse shapes ensuring that every pulse return to zero before the next start.
  - we should have pure rectangular,triangular and half-wave sinusodial pulses as options 
  - user should be able to vary the pulse rate as well as look at time domain waveforms 
  - we should and able to look at the spectra features 