/* -*- c++ -*- */
/*
 * Copyright 2004,2007,2008,2010,2012,2020 Free Software Foundation, Inc.
 * Copyright 2024 Marcus Müller
 *
 * This file is part of GNU Radio
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 */

#include "fft_v_fftw.h"
#include <gnuradio/thread/thread.h>
#include <volk/volk.h>
#include <algorithm>
#include <cstring>
#include <stdexcept>

namespace gr {
namespace fft {

namespace {

unsigned int resolve_input_size(int fft_size, int input_size)
{
    if (fft_size <= 0) {
        throw std::invalid_argument("fft_v: fft_size must be positive");
    }
    if (input_size == 0) {
        return fft_size;
    }
    if (input_size < 0) {
        throw std::invalid_argument("fft_v: input_size must be non-negative");
    }
    if (input_size > fft_size) {
        throw std::invalid_argument("fft_v: input_size must not exceed fft_size");
    }
    return input_size;
}

} // namespace

template <class T, bool forward>
typename fft_v<T, forward>::sptr fft_v<T, forward>::make(int fft_size,
                                                         const std::vector<float>& window,
                                                         bool shift,
                                                         int nthreads)
{
    return make(fft_size, window, shift, nthreads, 0);
}

template <class T, bool forward>
typename fft_v<T, forward>::sptr fft_v<T, forward>::make(int fft_size,
                                                         const std::vector<float>& window,
                                                         bool shift,
                                                         int nthreads,
                                                         int input_size)
{
    return gnuradio::make_block_sptr<fft_v_fftw<T, forward>>(
        fft_size, window, shift, nthreads, input_size);
}

template <class T, bool forward>
fft_v_fftw<T, forward>::fft_v_fftw(int fft_size,
                                   const std::vector<float>& window,
                                   bool shift,
                                   int nthreads,
                                   int input_size)
    : sync_block(
          "fft_v_fftw",
          io_signature::make(1, 1, resolve_input_size(fft_size, input_size) * sizeof(T)),
          io_signature::make(1, 1, fft_size * sizeof(gr_complex))),
      d_fft_size(fft_size),
      d_input_size(resolve_input_size(fft_size, input_size)),
      d_fft(fft_size, nthreads),
      d_shift(shift)
{
    if (!set_window(window))
        throw std::runtime_error("fft_v: window not the same length as input_size");
}

template <class T, bool forward>
void fft_v_fftw<T, forward>::set_nthreads(int n)
{
    gr::thread::scoped_lock window_lock(this->d_setlock);
    d_fft.set_nthreads(n);
}

template <class T, bool forward>
int fft_v_fftw<T, forward>::nthreads() const
{
    return d_fft.nthreads();
}

template <class T, bool forward>
bool fft_v_fftw<T, forward>::set_window(const std::vector<float>& window)
{
    gr::thread::scoped_lock window_lock(this->d_setlock);
    if (window.empty() || window.size() == d_input_size) {
        d_window = window;
        return true;
    } else
        return false;
}

template <>
void fft_v_fftw<gr_complex, true>::fft_and_shift(const gr_complex* in, gr_complex* out)
{
    gr_complex* dst = d_fft.get_inbuf();
    if (!d_window.empty()) {
        volk_32fc_32f_multiply_32fc(&dst[0], in, &d_window[0], d_input_size);
    } else {
        memcpy(dst, in, sizeof(gr_complex) * d_input_size);
    }
    std::fill(dst + d_input_size, dst + d_fft_size, gr_complex{});
    d_fft.execute();
    if (d_shift) {
        // round up
        unsigned int len = (d_fft_size + 1) / 2;
        memcpy(
            &out[0], &d_fft.get_outbuf()[len], sizeof(gr_complex) * (d_fft_size - len));
        memcpy(&out[d_fft_size - len], &d_fft.get_outbuf()[0], sizeof(gr_complex) * len);
    } else {
        memcpy(out, d_fft.get_outbuf(), sizeof(gr_complex) * d_fft_size);
    }
}

template <>
void fft_v_fftw<gr_complex, false>::fft_and_shift(const gr_complex* in, gr_complex* out)
{
    gr_complex* dst = d_fft.get_inbuf();
    if (d_shift) {
        const unsigned int offset = d_fft_size / 2;
        const unsigned int first_size = std::min(d_input_size, offset);
        if (d_input_size < d_fft_size) {
            std::fill(dst, dst + d_fft_size, gr_complex{});
        }

        if (!d_window.empty()) {
            if (first_size > 0) {
                volk_32fc_32f_multiply_32fc(
                    &dst[d_fft_size - offset], &in[0], &d_window[0], first_size);
            }
            if (d_input_size > offset) {
                volk_32fc_32f_multiply_32fc(
                    &dst[0], &in[offset], &d_window[offset], d_input_size - offset);
            }
        } else {
            if (first_size > 0) {
                memcpy(
                    &dst[d_fft_size - offset], &in[0], sizeof(gr_complex) * first_size);
            }
            if (d_input_size > offset) {
                memcpy(
                    &dst[0], &in[offset], sizeof(gr_complex) * (d_input_size - offset));
            }
        }
    } else if (!d_window.empty()) {
        volk_32fc_32f_multiply_32fc(&dst[0], in, &d_window[0], d_input_size);
        std::fill(dst + d_input_size, dst + d_fft_size, gr_complex{});
    } else {
        memcpy(dst, in, sizeof(gr_complex) * d_input_size);
        std::fill(dst + d_input_size, dst + d_fft_size, gr_complex{});
    }

    d_fft.execute();
    memcpy(out, d_fft.get_outbuf(), sizeof(gr_complex) * d_fft_size);
}

template <>
void fft_v_fftw<float, true>::fft_and_shift(const float* in, gr_complex* out)
{
    // copy input into optimally aligned buffer
    gr_complex* dst = d_fft.get_inbuf();
    if (!d_window.empty()) {
        for (unsigned int i = 0; i < d_input_size; i++) // apply window
            dst[i] = in[i] * d_window[i];
    } else {
        for (unsigned int i = 0; i < d_input_size; i++) // float to complex conversion
            dst[i] = in[i];
    }
    std::fill(dst + d_input_size, dst + d_fft_size, gr_complex{});

    d_fft.execute();
    if (d_shift) {
        // round up
        unsigned int len = (d_fft_size + 1) / 2;
        memcpy(
            &out[0], &d_fft.get_outbuf()[len], sizeof(gr_complex) * (d_fft_size - len));
        memcpy(&out[d_fft_size - len], &d_fft.get_outbuf()[0], sizeof(gr_complex) * len);
    } else {

        memcpy(out, d_fft.get_outbuf(), sizeof(gr_complex) * d_fft_size);
    }
}

template <>
void fft_v_fftw<float, false>::fft_and_shift(const float* in, gr_complex* out)
{
    // copy input into optimally aligned buffer
    gr_complex* dst = d_fft.get_inbuf();
    if (d_shift) {
        const unsigned int offset = d_fft_size / 2;
        const unsigned int first_size = std::min(d_input_size, offset);
        if (d_input_size < d_fft_size) {
            std::fill(dst, dst + d_fft_size, gr_complex{});
        }

        if (!d_window.empty()) {
            for (unsigned int i = 0; i < first_size; i++) {
                dst[d_fft_size - offset + i] = in[i] * d_window[i];
            }
            for (unsigned int i = offset; i < d_input_size; i++) {
                dst[i - offset] = in[i] * d_window[i];
            }
        } else {
            for (unsigned int i = 0; i < first_size; i++) {
                dst[d_fft_size - offset + i] = in[i];
            }
            for (unsigned int i = offset; i < d_input_size; i++) {
                dst[i - offset] = in[i];
            }
        }
    } else if (!d_window.empty()) {
        for (unsigned int i = 0; i < d_input_size; i++) // apply window
            dst[i] = in[i] * d_window[i];
        std::fill(dst + d_input_size, dst + d_fft_size, gr_complex{});
    } else {
        for (unsigned int i = 0; i < d_input_size; i++) // float to complex conversion
            dst[i] = in[i];
        std::fill(dst + d_input_size, dst + d_fft_size, gr_complex{});
    }

    // compute the fft
    d_fft.execute();

    // copy result to output stream
    memcpy(out, d_fft.get_outbuf(), sizeof(gr_complex) * d_fft_size);
}

template <class T, bool forward>
int fft_v_fftw<T, forward>::work(int noutput_items,
                                 gr_vector_const_void_star& input_items,
                                 gr_vector_void_star& output_items)
{
    auto in = reinterpret_cast<const T*>(input_items[0]);
    auto out = reinterpret_cast<gr_complex*>(output_items[0]);

    int count = 0;

    gr::thread::scoped_lock window_lock(this->d_setlock);
    while (count++ < noutput_items) {

        fft_and_shift(in, out);

        in += d_input_size;
        out += d_fft_size;
    }

    return noutput_items;
}

template class fft_v<gr_complex, true>;
template class fft_v<gr_complex, false>;
template class fft_v<float, true>;
template class fft_v<float, false>;
} /* namespace fft */
} /* namespace gr */
