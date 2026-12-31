/* -*- c++ -*- */
/*
 * Copyright 2004,2008,2010,2013,2020 Free Software Foundation, Inc.
 *
 * This file is part of GNU Radio
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 */

#include "wavfile_source_impl.h"
#include <gnuradio/io_signature.h>
#include <sys/types.h>
#include <cstring>
#include <limits>
#include <stdexcept>

namespace gr {
namespace blocks {

wavfile_source::sptr wavfile_source::make(const char* filename, bool repeat)
{
    return gnuradio::make_block_sptr<wavfile_source_impl>(filename, repeat, pmt::PMT_NIL);
}

wavfile_source::sptr wavfile_source::make_with_begin_tag(const char* filename,
                                                         bool repeat,
                                                         pmt::pmt_t begin_tag)
{
    // Check the key before the file is opened
    if (!begin_tag || (begin_tag != pmt::PMT_NIL && !pmt::is_symbol(begin_tag))) {
        throw std::invalid_argument(
            "wavfile_source: begin tag key must be a symbol or PMT_NIL");
    }
    return gnuradio::make_block_sptr<wavfile_source_impl>(filename, repeat, begin_tag);
}

wavfile_source_impl::wavfile_source_impl(const char* filename,
                                         bool repeat,
                                         pmt::pmt_t begin_tag)
    : sync_block("wavfile_source",
                 io_signature::make(0, 0, 0),
                 io_signature::make(1, 2, sizeof(float))),
      d_fp(NULL),
      d_repeat(repeat),
      d_h{}, // Init with zeros
      d_begin_tag(begin_tag),
      d_file_begin(begin_tag != pmt::PMT_NIL)
{
    SF_INFO sfinfo;

    sfinfo.format = 0;
    errno = 0;
    if (!(d_fp = sf_open(filename, SFM_READ, &sfinfo))) {
        if (errno) {
            d_logger->error("sf_open failed: {:s}: {:s}", filename, strerror(errno));
        } else {
            d_logger->error("sf_open failed: {:s}: {:s}", filename, sf_strerror(NULL));
        }
        throw std::runtime_error("Can't open WAV file.");
    }

    d_h.sample_rate = (unsigned)sfinfo.samplerate;
    d_h.nchans = sfinfo.channels;
    if (sfinfo.channels > s_max_channels) {
        throw std::runtime_error("Number of channels greater than " +
                                 std::to_string(s_max_channels) + " not supported.");
    }

    switch (sfinfo.format & SF_FORMAT_SUBMASK) {
    case SF_FORMAT_PCM_S8:
        d_h.bytes_per_sample = 1;
        break;
    case SF_FORMAT_PCM_16:
        d_h.bytes_per_sample = 2;
        break;
    case SF_FORMAT_PCM_24:
        d_h.bytes_per_sample = 3;
        break;
    case SF_FORMAT_PCM_32:
        d_h.bytes_per_sample = 4;
        break;
    case SF_FORMAT_PCM_U8:
        d_h.bytes_per_sample = 1;
        break;
    case SF_FORMAT_FLOAT:
        d_h.bytes_per_sample = 4;
        break;
    case SF_FORMAT_DOUBLE:
        d_h.bytes_per_sample = 8;
        break;
    }
    d_h.samples_per_chan = sfinfo.frames;

    if (d_h.samples_per_chan == 0) {
        throw std::runtime_error("WAV file does not contain any samples.");
    }

    set_output_multiple(s_items_size);
    d_buffer.resize(s_items_size * d_h.nchans);

    // Re-set the output signature
    set_output_signature(io_signature::make(1, d_h.nchans, sizeof(float)));
}

wavfile_source_impl::~wavfile_source_impl() { sf_close(d_fp); }

void wavfile_source_impl::add_begin_tags(int n_out_chans, int produced)
{
    const pmt::pmt_t pass = pmt::from_long(d_repeat_cnt);
    for (int chan = 0; chan < n_out_chans; chan++) {
        add_item_tag(chan, nitems_written(chan) + produced, d_begin_tag, pass);
    }
}

int wavfile_source_impl::work(int noutput_items,
                              gr_vector_const_void_star& input_items,
                              gr_vector_void_star& output_items)
{
    auto out = (float**)&output_items[0];
    int n_out_chans = output_items.size();
    int items = 0;
    int produced = 0;
    int errnum;
    sf_count_t samples;

    for (int i = 0; i < noutput_items; i += s_items_size) {
        samples = sf_read_float(d_fp, &d_buffer[0], d_h.nchans * s_items_size);
        items = (int)samples / d_h.nchans;
        for (int n = 0; n < items; n++) {
            for (int chan = 0; chan < d_h.nchans; chan++) {
                if (chan < n_out_chans) {
                    out[chan][n + produced] = d_buffer[chan + (n * d_h.nchans)];
                }
            }
        }

        // Tag the first item of a pass, once it was actually read
        if (d_file_begin && items > 0) {
            add_begin_tags(n_out_chans, produced);
            d_file_begin = false;
        }

        produced += items;

        // We're not going to deal with handling corrupt wav files,
        // so if they give us any trouble they won't be processed.
        // Serves them bloody right.

        errnum = sf_error(d_fp);
        if (errnum) {
            if (items == 0) {
                d_logger->error("WAV file has corrupted header or I/O error, {:s}",
                                sf_error_number(errnum));
                return -1;
            }
            return produced;
        }

        if (items < s_items_size) {
            if (!d_repeat) {
                // if nothing was read at all, say we're done.
                return produced ? produced : -1;
            }

            if (sf_seek(d_fp, 0, SEEK_SET) == -1) {
                d_logger->error("sf_seek failed: {:s}", strerror(errno));
                throw std::runtime_error("Seek error.");
            }
            // Passes are only counted when they are tagged
            if (d_begin_tag != pmt::PMT_NIL) {
                d_file_begin = true;
                // Saturate instead of overflowing (undefined behavior)
                if (d_repeat_cnt < std::numeric_limits<long>::max() &&
                    ++d_repeat_cnt == std::numeric_limits<long>::max()) {
                    d_logger->warn("begin tag pass counter saturated at {:d}",
                                   d_repeat_cnt);
                }
            }
        }
    }

    return produced;
}

} /* namespace blocks */
} /* namespace gr */
