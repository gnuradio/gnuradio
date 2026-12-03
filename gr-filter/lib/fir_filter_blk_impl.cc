/* -*- c++ -*- */
/*
 * Copyright 2004,2010,2012,2018 Free Software Foundation, Inc.
 *
 * This file is part of GNU Radio
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 */

#include "fir_filter_blk_impl.h"
#include <gnuradio/io_signature.h>
#include <volk/volk.h>

#include <algorithm>
#include <complex>
#include <cstddef>
#include <utility>

namespace gr {
namespace filter {

namespace {
// Convert the PMT value carried by a "taps" tag into a tap vector. The value
// is a vector or list of numbers matching the tap type, or a single number for
// a one-tap filter; typed uniform vectors (f32vector, c32vector, ...) as well
// as generic PMT vectors are accepted. The primary template keeps the class
// instantiable for tap types without a PMT representation.
template <class TAP_T>
struct tap_pmt_converter {
    static std::vector<TAP_T> get(const pmt::pmt_t&) { return {}; }
};

template <>
struct tap_pmt_converter<float> {
    static std::vector<float> get(const pmt::pmt_t& value)
    {
        if (pmt::is_f32vector(value)) {
            return pmt::f32vector_elements(value);
        }
        if (pmt::is_f64vector(value)) {
            const std::vector<double> v = pmt::f64vector_elements(value);
            return std::vector<float>(v.begin(), v.end());
        }
        if (pmt::is_real(value)) {
            return { static_cast<float>(pmt::to_double(value)) };
        }
        if (pmt::is_vector(value)) {
            std::vector<float> taps;
            const size_t len = pmt::length(value);
            taps.reserve(len);
            for (size_t i = 0; i < len; ++i) {
                const pmt::pmt_t elem = pmt::vector_ref(value, i);
                if (!pmt::is_real(elem)) {
                    return {};
                }
                taps.push_back(static_cast<float>(pmt::to_double(elem)));
            }
            return taps;
        }
        return {};
    }
};

template <>
struct tap_pmt_converter<gr_complex> {
    static std::vector<gr_complex> get(const pmt::pmt_t& value)
    {
        if (pmt::is_c32vector(value)) {
            return pmt::c32vector_elements(value);
        }
        if (pmt::is_c64vector(value)) {
            const std::vector<std::complex<double>> v = pmt::c64vector_elements(value);
            std::vector<gr_complex> taps;
            taps.reserve(v.size());
            for (const auto& t : v) {
                taps.push_back(static_cast<gr_complex>(t));
            }
            return taps;
        }
        if (pmt::is_complex(value)) {
            return { static_cast<gr_complex>(pmt::to_complex(value)) };
        }
        if (pmt::is_vector(value)) {
            std::vector<gr_complex> taps;
            const size_t len = pmt::length(value);
            taps.reserve(len);
            for (size_t i = 0; i < len; ++i) {
                const pmt::pmt_t elem = pmt::vector_ref(value, i);
                if (pmt::is_complex(elem)) {
                    taps.push_back(static_cast<gr_complex>(pmt::to_complex(elem)));
                } else if (pmt::is_real(elem)) {
                    taps.emplace_back(static_cast<float>(pmt::to_double(elem)), 0.0f);
                } else {
                    return {};
                }
            }
            return taps;
        }
        return {};
    }
};
} // namespace

template <class IN_T, class OUT_T, class TAP_T>
typename fir_filter_blk<IN_T, OUT_T, TAP_T>::sptr
fir_filter_blk<IN_T, OUT_T, TAP_T>::make(int decimation, const std::vector<TAP_T>& taps)
{
    return gnuradio::make_block_sptr<fir_filter_blk_impl<IN_T, OUT_T, TAP_T>>(decimation,
                                                                              taps);
}

template <class IN_T, class OUT_T, class TAP_T>
std::vector<TAP_T>
fir_filter_blk_impl<IN_T, OUT_T, TAP_T>::taps_from_pmt(const pmt::pmt_t& value)
{
    return tap_pmt_converter<TAP_T>::get(value);
}

template <class IN_T, class OUT_T, class TAP_T>
fir_filter_blk_impl<IN_T, OUT_T, TAP_T>::fir_filter_blk_impl(
    int decimation, const std::vector<TAP_T>& taps)
    : sync_decimator("fir_filter_blk<IN_T,OUT_T,TAP_T>",
                     io_signature::make(1, 1, sizeof(IN_T)),
                     io_signature::make(1, 1, sizeof(OUT_T)),
                     decimation),
      d_fir(taps),
      d_updated(false),
      d_taps_tag_key(pmt::mp("taps"))
{
    this->set_history(d_fir.ntaps());

    const int alignment_multiple = volk_get_alignment() / sizeof(float);
    this->set_alignment(std::max(1, alignment_multiple));
}

template <class IN_T, class OUT_T, class TAP_T>
void fir_filter_blk_impl<IN_T, OUT_T, TAP_T>::set_taps(const std::vector<TAP_T>& taps)
{
    gr::thread::scoped_lock l(this->d_setlock);
    d_fir.set_taps(taps);
    d_updated = true;
}

template <class IN_T, class OUT_T, class TAP_T>
std::vector<TAP_T> fir_filter_blk_impl<IN_T, OUT_T, TAP_T>::taps() const
{
    return d_fir.taps();
}

template <class IN_T, class OUT_T, class TAP_T>
int fir_filter_blk_impl<IN_T, OUT_T, TAP_T>::work(int noutput_items,
                                                  gr_vector_const_void_star& input_items,
                                                  gr_vector_void_star& output_items)
{
    gr::thread::scoped_lock l(this->d_setlock);

    const IN_T* in = (const IN_T*)input_items[0];
    OUT_T* out = (OUT_T*)output_items[0];

    if (d_updated) {
        this->set_history(d_fir.ntaps());
        d_updated = false;
        return 0; // history requirements may have changed.
    }

    // A tag with the key "taps" carries a new set of taps that becomes active
    // at the tagged input item. Process only the items before the first such
    // tag in this call and install the new taps for the next call, so that the
    // filtered output is not discontinuous within an output item.
    const unsigned decimation = this->decimation();
    const uint64_t ninput_items = static_cast<uint64_t>(noutput_items) * decimation;

    std::vector<gr::tag_t> tags;
    this->get_tags_in_window(tags, 0, 0, ninput_items, d_taps_tag_key);

    int noutput = noutput_items;
    std::vector<TAP_T> new_taps;
    std::optional<uint64_t> next_taps_tag;

    for (const auto& tag : tags) {
        if (d_applied_taps_tag && tag.offset <= *d_applied_taps_tag) {
            continue; // already handled in an earlier call
        }

        std::vector<TAP_T> taps = taps_from_pmt(tag.value);
        if (taps.empty()) {
            // Not a valid tap set for this block type; ignore the tag.
            d_applied_taps_tag = tag.offset;
            continue;
        }

        const uint64_t rel_offset = tag.offset - this->nitems_read(0);
        if (rel_offset >= ninput_items) {
            break;
        }

        // Round up to the next output item: every output item that starts
        // before the tag is still processed with the old taps.
        const uint64_t aligned =
            (rel_offset + static_cast<uint64_t>(decimation) - 1) / decimation;
        noutput = static_cast<int>(std::min<uint64_t>(aligned, noutput));

        new_taps = std::move(taps);
        next_taps_tag = tag.offset;
        break;
    }

    if (noutput > 0) {
        if (decimation == 1) {
            d_fir.filterN(out, in, noutput);
        } else {
            d_fir.filterNdec(out, in, noutput, decimation);
        }
    }

    if (next_taps_tag) {
        d_fir.set_taps(new_taps);
        d_applied_taps_tag = *next_taps_tag;
        d_updated = true;
    }

    return noutput;
}

template class fir_filter_blk<gr_complex, gr_complex, gr_complex>;
template class fir_filter_blk<gr_complex, gr_complex, float>;
template class fir_filter_blk<float, gr_complex, gr_complex>;
template class fir_filter_blk<float, float, float>;
template class fir_filter_blk<float, std::int16_t, float>;
template class fir_filter_blk<std::int16_t, gr_complex, gr_complex>;
} /* namespace filter */
} /* namespace gr */
