#!/usr/bin/env python3
''' abiftool.py - conversion to/from .abif to other electoral expressions '''

# Copyright (C) 2023 Rob Lanphier
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import argparse
from datetime import datetime, timezone
import json
import os
import sys


INPUT_FORMATS = [
    {'abif': 'ABIF format'},
    {'debtally': 'Election output format used by the Debian Project'},
    {'jabmod': 'Internal JSON ABIF model (Json ABIF MODel)'},
    {'nameq': 'Brian Olson\'s format which URL-encoded version of the raw ballots'},
    {'preflib': 'Files downloaded from preflib.org'},
    {'sfjson': 'San Francisco JSON CVR format'},
    {'stlcvr': 'St. Louis Hart Verity XML CVR (zip container)'},
    {'sftxt': 'Text files published by the City and County of San Francisco'},
    {'widj': 'Legacy format from Electowidget'}
]

OUTPUT_FORMATS = [
    {'abif': 'ABIF format'},
    {'csvrank': 'CSV rank format used by the online RCV tool by Dan Eckam'},
    {'dot': 'Graphviz DOT format showing pairwise matchups'},
    {'html': 'Full HTML output from <html> to </html>'},
    {'html_snippet': 'HTML snippet that does not includes the <head> elements'},
    {'irvjson': 'JSON format representing IRV election results'},
    {'jabmod': 'Internal JSON ABIF model (Json ABIF MODel)'},
    {'json': 'JSON format as specified in corresponding modifier'},
    {'nameq': 'Brian Olson\'s format which URL-encoded version of the raw ballots'},
    {'paircountjson': 'Pairwise ballot counts'},
    {'svg': 'SVG output showing pairwise matchups and Copeland wins/losses/ties'},
    {'text': 'Text table showing pairwise matchups and Copeland wins/losses/ties'},
    {'winlosstiejson': 'JSON format representing win, loss, and tie counts'}
]

MODIFIERS = [
    {'approval': 'Show approval voting results (strategic simulation)'},
    {'candlist': 'List all candidates at the beginning of output'},
    {'Copeland': 'Show pairwise table and Copeland winner (default)'},
    {'consolidate': 'Consolidate votelines if possible'},
    {'FPTP': 'Show FPTP results'},
    {'IRV': 'Show IRV/RCV results'},
    {'IRVextra': 'Extra data for deep analysis of IRV elections'},
    {'jcomments': 'Put comments in jabmod output if available'},
    {'margins': 'Use margin-based victory measurements in pairwise summaries'},
    {'notices': 'Include notices in output (when combined with voting methods)'},
    {'pairlist': 'List all pairwise matchups with victory data'},
    {'pairwise': 'Show pairwise table (possibly without winlosstie info)'},
    {'score': 'Provide score results'},
    {'STAR': 'Provide STAR results'},
    {'svg': 'Add SVG to the output if avaiable'},
    {'winning-votes': 'Use winning-votes victory measurements in pairwise summaries'},
    {'winlosstie': 'Provide win-loss-tie table (default)'},
    {'transform-ballots': 'Transform ballots prior to tabulation when needed (e.g., Approval→Ranked for IRV)'}
]

ABIF_VERSION = "0.1"
ABIFMODEL_LIMIT = 2500


def gen_epilog():
    ''' Generate format list for --help '''
    def help_text(caption='XX', bullet='* ',
                  dictlist=None):
        retval = f"{caption}:\n"
        for fmtdicts in dictlist:
            for fkey, fdesc in fmtdicts.items():
                retval += f"{bullet} {fkey}: {fdesc}\n"
        return retval
    retval = ''
    retval += help_text(caption="Input formats", bullet="--from",
                        dictlist=INPUT_FORMATS)
    retval += "\n"
    retval += help_text(caption="Output formats", bullet="--to",
                        dictlist=OUTPUT_FORMATS)
    retval += "\n"
    retval += help_text(caption="Modifiers",
                        bullet="--modifier", dictlist=MODIFIERS)
    return retval


def get_keys_from_dict_list(dictlist):
    retval = [key for d in dictlist for key in d]
    return retval


class _VersionAction(argparse.Action):
    """Print the version and exit, looking it up only when asked."""

    def __init__(self, option_strings, dest=argparse.SUPPRESS,
                 default=argparse.SUPPRESS, help=None):
        super().__init__(option_strings, dest=dest, default=default,
                         nargs=0, help=help)

    def __call__(self, parser, namespace, values, option_string=None):
        from abiflib.version import abiftool_version
        print(f"abiftool {abiftool_version()}")
        parser.exit()


def _build_parser():
    parser = argparse.ArgumentParser(
        description='Convert between .abif and JSON formats',
        epilog=gen_epilog(),
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument('--version', action=_VersionAction,
                        help='Print the abiftool version and exit')
    parser.add_argument('--profile-output', metavar='PATH', help='Write cProfile output to this file')
    parser.add_argument('--analyze-zip', metavar='PATH', help='Analyze a NYC CVR ZIP (nycdems) and write a header report')
    parser.add_argument('--report-out', metavar='PATH', help='Path to write analysis report', default='docs/nyc-2025-cvr-columns.txt')
    parser.add_argument('--debug-headers', action='store_true', help='Enable verbose NYC header diagnostics')

    validinfmts = get_keys_from_dict_list(INPUT_FORMATS)
    validoutfmts = get_keys_from_dict_list(OUTPUT_FORMATS)
    validmod = get_keys_from_dict_list(MODIFIERS)
    parser.add_argument('--container', metavar='PATH',
                        help='Container file (e.g., zip, tar.gz)')
    parser.add_argument('input_file', nargs='*',
                        help='Input file(s) to convert (--help for list of options)')
    parser.add_argument('-d', '--debug', action="store_true",
                        help='Output debug information if available')
    parser.add_argument('--from', '-f', dest='fromfmt', choices=validinfmts,
                        help='Input format (overrides file extension)')
    parser.add_argument('--fromfmt', choices=validinfmts, help=argparse.SUPPRESS)
    parser.add_argument('-t', '--to', choices=validoutfmts, default="text",
                        help='Output format (--help for list of options)')
    parser.add_argument("-m", "--modifier", action='append',
                        choices=validmod, help='Catch-all for modified output specifiers.')
    parser.add_argument("-w", "--width", type=int, default=160,
                        help="width when rendering output with texttable lib")
    parser.add_argument('--cleanws', action="store_true",
                        help='Clean whitespace in ABIF file')
    parser.add_argument('--add-scores', action="store_true",
                        help='Add scores to votelines when only rankings are provided')
    parser.add_argument('--contestid', type=int,
                        help='Contest ID from container (native for sfjson, positional for stlcvr)')
    parser.add_argument('--contest',
                        help='Contest selection by name or slug (format-agnostic)')
    parser.add_argument('-l', '--list-contests', action='store_true',
                        help='List contests in a container and exit')
    parser.add_argument('--list-contests-json', action='store_true',
                        help='List contests as JSON and exit')
    return parser


def _print_completions(parser, args):
    """Write one candidate per line, or :files to request Bash filename completion."""
    if len(args) < 3:
        return
    cursor_text, current, *words = args
    try:
        cursor = int(cursor_text)
    except ValueError:
        return
    if not 1 <= cursor <= len(words):
        return

    previous_words = words[1:cursor]
    if '--' in previous_words:
        print(':files')
        return

    # argparse has no public iterator over registered options and their actions.
    options = parser._option_string_actions
    option, equals, value = current.partition('=')
    if equals and option.startswith('--'):
        action = options.get(option)
        if action is None or action.nargs == 0:
            return
        prefix = option + equals
    else:
        previous = previous_words[-1] if previous_words else ''
        if previous == '=' and len(previous_words) >= 2:
            previous = previous_words[-2]
        action = options.get(previous)
        if action is None or action.nargs == 0:
            if current.startswith('-'):
                for option, candidate in options.items():
                    if option.startswith(current) and candidate.help != argparse.SUPPRESS:
                        print(option)
            else:
                print(':files')
            return
        prefix, value = '', current

    if action.choices is not None:
        for choice in action.choices:
            if str(choice).startswith(value):
                print(prefix + str(choice))
    elif action.metavar == 'PATH':
        print(':files')


# Tab completion needs only the argument definitions.
if __name__ == "__main__" and sys.argv[1:2] == ['--complete']:
    _print_completions(_build_parser(), sys.argv[2:])
    sys.exit(0)

try:
    from abiflib import *
    from abiflib.sfjson_fmt import (
        convert_sfjson_to_jabmod,
        list_contests as list_sfjson_contests,
        get_contest_list as get_sfjson_contests,
    )
    from abiflib.stlcvr_fmt import (
        convert_stlcvr_to_jabmod,
        list_contests as list_stlcvr_contests,
        get_contest_list as get_stlcvr_contests,
    )
except ModuleNotFoundError as e:
    print(f"ModuleNotFoundError: {e.name}\n")
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    print("Please install the following modules listed in abiftool/requirements.txt:\n")
    with open("requirements.txt", "r") as req_file:
        print(req_file.read())
    print("You may also run 'pip install -r requirements.txt' to install all modules.")
    sys.exit()


def main():
    """Convert between .abif-adjacent formats."""
    parser = _build_parser()
    if sys.argv[1:2] == ['--complete']:
        return _print_completions(parser, sys.argv[2:])

    args = parser.parse_args()
    validinfmts = get_keys_from_dict_list(INPUT_FORMATS)
    validoutfmts = get_keys_from_dict_list(OUTPUT_FORMATS)
    if args.debug_headers:
        try:
            import abiflib.nycdem_fmt as nyc_fmt

            nyc_fmt.set_debug_headers(True)
        except Exception as exc:
            print(f"Warning: unable to enable NYC header debugging ({exc})")
    abiflib_test_log(f"cmd: {' '.join(sys.argv)}")
    pr = None
    profile_filename = None
    if os.environ.get("ABIFTOOL_DEBUG") or args.profile_output:
        import cProfile
        if args.profile_output:
            profile_filename = args.profile_output
        else:
            if not profile_filename:
                cprof_dir = 'timing'
                timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
                if not os.path.exists(cprof_dir):
                    os.makedirs(cprof_dir)
                profile_filename = os.path.join(cprof_dir, f'c{timestamp}.cprof')
        pr = cProfile.Profile()
        pr.enable()

    # Special analysis mode for NYC CVR ZIPs (format-agnostic entry)
    if args.analyze_zip:
        try:
            from abiflib.nycdem_fmt import discover_headers_in_zip, save_header_report
        except Exception as e:
            print(f"Error: NYC analysis dependencies not available: {e}")
            sys.exit(1)
        report = discover_headers_in_zip(args.analyze_zip, sample_rows=5)
        save_header_report(args.report_out, report)
        print(f"Wrote header report to {args.report_out}")
        return

    if not args.input_file and not args.list_contests and not args.list_contests_json and not args.container:
        parser.error("Missing input file.  Please specify an input file or "
                     "container file.")
    elif (args.list_contests or args.list_contests_json) and not args.container:
        print("Error: The --list-contests flags require a --container file.")
        sys.exit()
    elif (args.list_contests or args.list_contests_json) and args.container:
        # Route to the appropriate contest lister based on input format
        if args.fromfmt == 'sfjson':
            if args.list_contests_json:
                contests = get_sfjson_contests(args.container)
                payload = {'format': 'sfjson', 'container': args.container, 'contests': contests}
                print(json.dumps(payload, indent=2))
            else:
                list_sfjson_contests(args.container)
        elif args.fromfmt == 'stlcvr':
            if args.list_contests_json:
                contests = get_stlcvr_contests(args.container)
                payload = {'format': 'stlcvr', 'container': args.container, 'contests': contests}
                print(json.dumps(payload, indent=2))
            else:
                list_stlcvr_contests(args.container)
        else:
            print(f"Error: --list-contests with --container is not supported for format '{args.fromfmt}' yet.")
        sys.exit()

    # Determine input format based on file extension or override from
    # the "--from" option
    if args.fromfmt:
        input_format = args.fromfmt
    elif args.input_file and args.input_file[0] == '-':
        parser.error("The --from option is required with '-'")
    elif args.input_file and args.input_file[0].find('.') >= 0:
        _, file_extension = args.input_file[0].rsplit('.', 1)
        input_format = file_extension
    else:
        input_format = 'abif'
    if input_format not in validinfmts:
        print(f"Error: Unsupported input format '{input_format}'")
        return

    inputstr = ""
    inputblobs = []
    if args.input_file == '-' or args.input_file == ['-']:
        inputstr = sys.stdin.read()
    elif type(args.input_file) is list:
        for i, infile in enumerate(args.input_file):
            if not os.path.exists(infile):
                print(f"The file '{infile}' doesn't exist.")
                sys.exit()
            with open(infile, "r") as f:
                inputstr = f.read()
            inputblobs.append(inputstr)
    elif not os.path.exists(args.input_file):
        print(f"The file '{args.input_file}' doesn't exist.")
        sys.exit()
    else:
        with open(args.input_file, "r") as f:
            inputstr = f.read()
    if args.modifier:
        modifiers = set(args.modifier)
    else:
        # Default pairwise summaries (no consolidation unless requested)
        modifiers = set(['candlist', 'Copeland', 'winlosstie'])
    add_ratings = args.add_scores

    storecomments = 'jcomments' in modifiers
    if 'list-contests' in modifiers:
        if args.container:
            list_contests(args.container)
            sys.exit()
        else:
            print("Error: The --list-contests modifier requires a container specified with --container.")
            sys.exit()

    if args.container:
        # Resolve contest selection precedence: --contest then --contestid
        resolved_contestid = args.contestid
        if args.contest:
            want = args.contest.strip().lower()
            if input_format == 'sfjson':
                contests = get_sfjson_contests(args.container)
                matches = [c for c in contests if (c.get('name') or '').strip().lower() == want]
                if not matches:
                    valid = ', '.join([str(c.get('name')) for c in contests])
                    print(f"Error: contest '{args.contest}' not found. Available: {valid}")
                    sys.exit()
                if len(matches) > 1:
                    print(f"Error: multiple contests matched '{args.contest}'. Please use --contestid.")
                    sys.exit()
                resolved_contestid = matches[0]['native_id']
            elif input_format == 'stlcvr':
                contests = get_stlcvr_contests(args.container)
                chosen = None
                for c in contests:
                    cname = (c.get('name') or '').strip().lower()
                    cslug = (c.get('slug') or '').strip().lower()
                    if want == cname or want == cslug:
                        if chosen is not None:
                            print(f"Error: multiple contests matched '{args.contest}'. Please use --contestid.")
                            sys.exit()
                        chosen = c
                if not chosen:
                    valid = ', '.join([(c.get('slug') or c.get('name')) for c in contests])
                    print(f"Error: contest '{args.contest}' not found. Available: {valid}")
                    sys.exit()
                resolved_contestid = chosen['pos']  # 1-based positional index

        if input_format == 'sfjson':
            abifmodel = convert_sfjson_to_jabmod(args.container, contestid=resolved_contestid)
        elif input_format == 'stlcvr':
            abifmodel = convert_stlcvr_to_jabmod(args.container, contestid=resolved_contestid)
        else:
            print(f"Error: The --container flag is not supported for the '{input_format}' format yet.")
            sys.exit()
    elif (input_format == 'abif'):
        try:
            abifmodel = convert_abif_to_jabmod(inputstr,
                                               cleanws=args.cleanws,
                                               add_ratings=add_ratings,
                                               storecomments=storecomments)
        except ABIFVotelineException as e:
            print(f"ERROR: {e.message}")
            raise
    elif (input_format == 'debtally'):
        rawabifstr = convert_debtally_to_abif(inputstr)
        abifmodel = convert_abif_to_jabmod(rawabifstr)
    elif (input_format == 'jabmod'):
        abifmodel = json.loads(inputstr)
    elif (input_format == 'nameq'):
        abifmodel = convert_nameq_to_jabmod(inputstr)
    elif (input_format == 'preflib'):
        rawabifstr = convert_preflib_str_to_abif(inputstr)
        abifmodel = convert_abif_to_jabmod(rawabifstr)
    elif (input_format == 'sftxt'):
        abifmodel = convert_sftxt_to_jabmod(inputblobs[0], inputblobs[1])
    elif (input_format == 'widj'):
        abifmodel = convert_widj_to_jabmod(inputstr)
    else:
        outstr = f"Cannot convert from {input_format} yet."
        print(outstr)
        sys.exit()

    # global modifiers
    if 'consolidate' in modifiers:
        abifmodel = consolidate_jabmod_voteline_objects(abifmodel)

    # the "-t/--to" option
    output_format = args.to
    if output_format not in validoutfmts:
        print(f"Error: Unsupported output format '{output_format}'")
        return

    outstr = ''
    if (output_format == 'abif'):
        outstr += convert_jabmod_to_abif(abifmodel)
    elif (output_format == 'csvrank'):
        outstr += get_ranking_output_csv(abifmodel)
    elif (output_format == 'dot'):
        copecount = full_copecount_from_abifmodel(abifmodel)
        outstr += copecount_diagram(copecount, outformat='dot')
    elif (output_format == 'html'):
        outstr += htmltable_pairwise_and_winlosstie(abifmodel)
    elif (output_format == 'html_snippet'):
        copecount = full_copecount_from_abifmodel(abifmodel)
        if 'svg' in modifiers:
            svg_text = copecount_diagram(copecount, outformat='svg')
        else:
            svg_text = None
        outstr = htmltable_pairwise_and_winlosstie(abifmodel,
                                                   snippet=True,
                                                   validate=True,
                                                   modlimit=ABIFMODEL_LIMIT,
                                                   svg_text=svg_text,
                                                   modifiers=modifiers)
    elif (output_format in ['irvjson', 'json', 'paircountjson']):
        # 'irvjson' and 'paircountjson' are deprecated in favor of
        # "-t 'json'" and "-m" with desired output modifier

        if output_format == 'irvjson' or 'IRV' in modifiers:
            include_irv_extra = 'IRVextra' in modifiers
            IRV_dict = IRV_dict_from_jabmod(
                abifmodel, include_irv_extra=include_irv_extra)
            outstr += json.dumps(clean_dict(IRV_dict), indent=4)
        elif output_format == 'paircountjson' or 'pairwise' in modifiers:
            # Transform ballots for pairwise if requested; handled in abiflib
            transform_pair = False
            try:
                from abiflib.util import find_ballot_type
                transform_pair = ('transform-ballots' in modifiers) and (find_ballot_type(abifmodel) != 'ranked')
            except Exception:
                transform_pair = ('transform-ballots' in modifiers)

            from abiflib.pairwise_tally import pairwise_result_from_abifmodel
            pairwise_result = pairwise_result_from_abifmodel(abifmodel, transform_ballots=transform_pair)
            if 'notices' in modifiers:
                outstr += json.dumps(pairwise_result, indent=4)
            else:
                outstr += json.dumps(pairwise_result['pairwise_matrix'], indent=4)
        elif 'STAR' in modifiers:
            STAR_dict = STAR_result_from_abifmodel(abifmodel)
            outstr += json.dumps(STAR_dict, indent=4)
        elif 'FPTP' in modifiers:
            FPTP_dict = FPTP_result_from_abifmodel(abifmodel)
            outstr += json.dumps(FPTP_dict, indent=4)
        elif 'approval' in modifiers:
            approval_dict = approval_result_from_abifmodel(abifmodel)
            outstr += json.dumps(approval_dict, indent=4)
        elif 'score' in modifiers:
            score_dict = enhanced_score_result_from_abifmodel(abifmodel)
            outstr += json.dumps(score_dict, indent=4)
        elif 'pairlist' in modifiers:
            # Determine victory method from modifiers
            victory_method = 'winning-votes'  # default
            if 'margins' in modifiers:
                victory_method = 'margins'

            pairdict = pairwise_count_dict(abifmodel)
            victory_data = calculate_pairwise_victory_sizes(pairdict, victory_method)

            # Convert to JSON-friendly format
            pairlist_dict = {
                'victory_method': victory_method,
                'pairwise_matchups': victory_data
            }
            outstr += json.dumps(pairlist_dict, indent=4)
        else:
            outstr += "Please specify modifier or choose 'jabmod' output format"
    elif (output_format == 'jabmod'):
        outstr += json.dumps(abifmodel, indent=4)
    elif (output_format == 'nameq'):
        outstr += convert_jabmod_to_nameq(abifmodel)
    elif (output_format == 'svg'):
        copecount = full_copecount_from_abifmodel(abifmodel)
        outstr += copecount_diagram(copecount, outformat='svg')
    elif (output_format == 'text'):
        # Add pairwise summary at the top if pairwise methods are requested
        if 'winlosstie' in modifiers or 'pairwise' in modifiers or 'Copeland' in modifiers:
            # Determine victory method from modifiers
            victory_method = 'winning-votes'  # default
            if 'margins' in modifiers:
                victory_method = 'margins'

            # Generate and display pairwise summary (respect transform)
            transform_pair = False
            try:
                from abiflib.util import find_ballot_type
                transform_pair = ('transform-ballots' in modifiers) and (find_ballot_type(abifmodel) != 'ranked')
            except Exception:
                transform_pair = ('transform-ballots' in modifiers)

            from abiflib.pairwise_tally import pairwise_result_from_abifmodel
            pairwise_result = pairwise_result_from_abifmodel(abifmodel, transform_ballots=transform_pair)
            pairdict = pairwise_result['pairwise_matrix']
            wltdict = winlosstie_dict_from_pairdict(abifmodel['candidates'], pairdict)
            victory_data = calculate_pairwise_victory_sizes(pairdict, victory_method)

            outstr += generate_pairwise_summary_text(abifmodel, wltdict, victory_data, victory_method)
            outstr += "\n"

        if 'candlist' in modifiers:
            outstr += candlist_text_from_abif(abifmodel)
        if 'winlosstie' in modifiers:
            outstr += texttable_pairwise_and_winlosstie(abifmodel)
        if 'pairwise' in modifiers:
            if 'notices' in modifiers:
                # Use new function that includes notices
                from abiflib.pairwise_tally import get_pairwise_report
                outstr += get_pairwise_report(abifmodel, transform_ballots=transform_pair)
            else:
                # Use original function for backward compatibility
                pairdict = pairwise_count_dict(abifmodel)
                outstr += textgrid_for_2D_dict(twodimdict=pairdict,
                                               tablelabel='   Loser ->\nv Winner',
                                               width=args.width)
        if 'FPTP' in modifiers:
            # fptpdict = FPTP_dict_from_jabmod(abifmodel)
            outstr += get_FPTP_report(abifmodel)
        if 'approval' in modifiers:
            outstr += get_approval_report(abifmodel)
        if 'IRV' in modifiers:
            include_irv_extra = 'IRVextra' in modifiers
            # Optionally transform approval ballots to ranked (Option F)
            abif_for_irv = abifmodel
            try:
                from abiflib.util import find_ballot_type
                bt = find_ballot_type(abifmodel)
            except Exception:
                bt = None
            if ('transform-ballots' in modifiers) and bt and bt != 'ranked':
                from abiflib.approval_tally import build_ranked_from_choose_many
                abif_for_irv = build_ranked_from_choose_many(abifmodel)

            irvdict = IRV_dict_from_jabmod(
                abif_for_irv, include_irv_extra=include_irv_extra)
            outstr += get_IRV_report(irvdict)
            # Append notices if requested
            if 'notices' in modifiers:
                from abiflib.text_output import format_notices_for_text_output
                notices = list(irvdict.get('notices', []))
                if bt and bt != 'ranked':
                    notices.append({
                        'notice_type': 'warning',
                        'short': 'Note — ranked ballots inferred from choose-many ballots and approval results',
                        'long': (
                            'IRV/RCV was not used in this election. The ranked ballots shown here were inferred '
                            'from choose-many ballots using approval results to create a deterministic global order '
                            'within each voter’s approved set. These results are hypothetical and provided for what-if analysis.'
                        )
                    })
                if notices:
                    outstr += format_notices_for_text_output(notices)
        if 'score' in modifiers:
            outstr += score_report(abifmodel)
        if 'STAR' in modifiers:
            # check if the first voteline candidate has a rating
            if abifmodel_has_ratings(abifmodel):
                outstr += STAR_report(abifmodel)
            else:
                outstr += "No stars/scores available."
                outstr += "  Please use --add-scores to extrapolate score from ranks."
        if 'Copeland' in modifiers:
            copecount = full_copecount_from_abifmodel(abifmodel)
            outstr += Copeland_report(abifmodel['candidates'], copecount)
    elif (output_format == 'winlosstiejson'):
        pairdict = pairwise_count_dict(abifmodel)
        wltdict = winlosstie_dict_from_pairdict(abifmodel['candidates'], pairdict)
        outstr += json.dumps(wltdict, indent=4)
    else:
        outstr += f"Cannot convert to {output_format} yet."

    if pr is not None and profile_filename:
        pr.disable()
        pr.dump_stats(profile_filename)

    print(outstr)
    if args.debug:
        global DEBUGARRAY
        print(f"{DEBUGARRAY=}")


if __name__ == "__main__":
    main()
