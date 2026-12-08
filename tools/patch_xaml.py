"""Add the game's own UI narration to the controller radial menus.

Edits ui/hud/controls/relicradialmenu.xaml text (from the game's UI.sga) so that
- selecting an item on any radial ring speaks: name, cost, reason it is unavailable
- switching radial menus with the d-pad (and opening the radial) speaks the menu name

It uses only the game's own narration (esActions:TextToSpeechAction with
Setting="UIElementNarration"), so it follows the in-game UI Narration setting.

usage: python -I patch_xaml.py original.xaml patched.xaml
"""
import sys

MARKER = 'AoE4 Access radial narration'

NS_OLD = 'xmlns:esControls="clr-namespace:WPFGUI.Shared.Controls;assembly=EngineUI"'
NS_NEW = NS_OLD + ' xmlns:esActions="clr-namespace:WPFGUI.Shared.Actions;assembly=EngineUI"'

ROOT_END = 'mc:Ignorable="d">'


def res(path):
    return ('<Binding Path="%s" FallbackValue="" TargetNullValue="" />' % path)


def speech_template(key, parts, fmt):
    binds = '\n'.join('                                ' + res(p) for p in parts)
    return '''
    <DataTemplate x:Key="%s">
        <Grid Width="0" Height="0">
            <Grid.Triggers>
                <EventTrigger RoutedEvent="FrameworkElement.Loaded">
                    <esActions:TextToSpeechAction Setting="UIElementNarration">
                        <esActions:TextToSpeechAction.Text>
                            <MultiBinding StringFormat="%s">
%s
                            </MultiBinding>
                        </esActions:TextToSpeechAction.Text>
                    </esActions:TextToSpeechAction>
                </EventTrigger>
            </Grid.Triggers>
        </Grid>
    </DataTemplate>
''' % (key, fmt, binds)


def speaker_style(key, template_key, selected_binding):
    return '''
    <Style x:Key="%s" TargetType="{x:Type ContentControl}">
        <Setter Property="Width" Value="0" />
        <Setter Property="Height" Value="0" />
        <Setter Property="Focusable" Value="False" />
        <Setter Property="IsTabStop" Value="False" />
        <Setter Property="IsHitTestVisible" Value="False" />
        <Setter Property="Content" Value="{Binding}" />
        <Setter Property="ContentTemplate" Value="{x:Null}" />
        <Style.Triggers>
            <DataTrigger Binding="%s" Value="True">
                <Setter Property="ContentTemplate" Value="{StaticResource %s}" />
            </DataTrigger>
        </Style.Triggers>
    </Style>
''' % (key, selected_binding, template_key)


RING_SELECTED = ('{Binding IsSelected, RelativeSource={RelativeSource '
                 'AncestorType=sControls:RelicRadialMenuControlItemContainer}}')

ITEM_PARTS = ['Properties.UIInfo.Name',
              'Resources[0].Amount', 'Resources[0].Name',
              'Resources[1].Amount', 'Resources[1].Name',
              'Resources[2].Amount', 'Resources[2].Name',
              'Resources[3].Amount', 'Resources[3].Name',
              'ReasonUnavailable']
ITEM_FMT = '{}{0}. {1} {2} {3} {4} {5} {6} {7} {8}. {9}'

RESOURCES = ('\n    <!--  ' + MARKER + ': speaks the selected radial item and menu  -->'
             + speech_template('AccessRadialItemSpeech', ITEM_PARTS, ITEM_FMT)
             + speech_template('AccessRadialPovSpeech', ['PovPlayer.Name'], '{}{0}')
             + speech_template('AccessRadialMenuSpeech', ['UIInfo.Name'], '{}{0}')
             + speaker_style('AccessRadialItemSpeaker', 'AccessRadialItemSpeech', RING_SELECTED)
             + speaker_style('AccessRadialPovSpeaker', 'AccessRadialPovSpeech', RING_SELECTED)
             + speaker_style('AccessRadialMenuSpeaker', 'AccessRadialMenuSpeech', '{Binding IsSelected}'))

ITEM_SPEAKER = '<ContentControl Style="{StaticResource AccessRadialItemSpeaker}" />'
POV_SPEAKER = '<ContentControl Style="{StaticResource AccessRadialPovSpeaker}" />'


def wrap_template(x, key, speaker):
    """Wrap a DataTemplate's single root element in a Grid that also holds the speaker."""
    start = x.index('<DataTemplate x:Key="%s"' % key)
    body = x.index('>', start) + 1
    end = x.index('</DataTemplate>', body)
    inner = x[body:end]
    new = '\n        <Grid>\n            ' + speaker + inner.rstrip() + '\n        </Grid>\n    '
    return x[:body] + new + x[end:]


def first_child_of_root_grid(x, key, speaker):
    start = x.index('<DataTemplate x:Key="%s"' % key)
    g = x.index('<Grid>', start)
    assert g - start < 300, key
    g += len('<Grid>')
    return x[:g] + '\n            ' + speaker + x[g:]


def patch(x):
    if MARKER in x:
        raise SystemExit('already patched')
    assert x.count(NS_OLD) == 1
    x = x.replace(NS_OLD, NS_NEW)
    assert x.count(ROOT_END) == 1
    x = x.replace(ROOT_END, ROOT_END + '\n' + RESOURCES)

    # ring item templates whose root is a single button
    for key in ('RelicRadialMenuIssuableTemplate', 'RelicRadialMenuGovernmentIssuableTemplate',
                'RelicSiteMenuIssuableTemplate'):
        x = wrap_template(x, key, ITEM_SPEAKER)
    # ring item templates whose root already is a Grid
    x = first_child_of_root_grid(x, 'RelicRadialMenuRegimentsIssuableTemplate', ITEM_SPEAKER)
    x = first_child_of_root_grid(x, 'RelicRadialMenuReplayPovIssuableTemplate', POV_SPEAKER)

    # d-pad menu switch: one speaker per direction
    anchor = '                        <!--  Text Layer - below dpad  -->'
    assert x.count(anchor) == 1
    spk = ''.join('                        <ContentControl DataContext="{Binding [Contextual%s]}" '
                  'Style="{StaticResource AccessRadialMenuSpeaker}" />\n' % d
                  for d in ('Left', 'Right', 'Bottom', 'Top'))
    x = x.replace(anchor, spk + anchor)
    return x


if __name__ == '__main__':
    src = open(sys.argv[1], 'rb').read()
    bom = src.startswith(b'\xef\xbb\xbf')
    text = src.decode('utf-8-sig')
    out = patch(text)
    open(sys.argv[2], 'wb').write((b'\xef\xbb\xbf' if bom else b'') + out.encode('utf-8'))
    print('patched', len(text), '->', len(out))
